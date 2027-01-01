#!/usr/bin/env python3
"""Export .docx to .pdf via LibreOffice UNO with TWO-PASS TOC/index & field updates.

Must be executed with LibreOffice's bundled Python interpreter:
    "C:\\Program Files\\LibreOffice\\program\\python.exe" docs\\bao_cao\\export_docx_to_pdf_uno.py <input.docx> <output.pdf>

Actions performed:
1. Spawns headless soffice.exe with an isolated temporary UserInstallation profile and socket port 2002.
2. Connects via UNO, opens <input.docx> hidden.
3. Calls doc.getTextFields().refresh() and iterates doc.getDocumentIndexes() calling idx.update() TWICE
   (second pass stabilizes page numbers after TOC/LOF/LOT/LOL pagination expands).
4. Calls doc.store() so updated TOC/LOF/LOT/LOL caches persist inside <input.docx>.
5. Exports PDF using writer_pdf_Export filter to <output.pdf>.
6. Cleanly closes document, terminates spawned soffice.exe, and deletes temp profile directory.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
import re

SOFFICE_EXE = r"C:\Program Files\LibreOffice\program\soffice.exe"
UNO_HOST = "127.0.0.1"
UNO_PORT = 2002
CONNECT_TIMEOUT_SEC = 30.0


def _ensure_update_fields_xml(docx_path: pathlib.Path) -> None:
    """Re-inject <w:updateFields w:val="true"/> into word/settings.xml after UNO doc.store()."""
    tmp_path = docx_path.with_suffix(".docx.tmp")
    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/settings.xml":
                xml_txt = data.decode("utf-8")
                if re.search(r"<w:updateFields\b", xml_txt):
                    xml_txt = re.sub(
                        r"<w:updateFields\b[^/]*/>",
                        '<w:updateFields w:val="true"/>',
                        xml_txt,
                    )
                else:
                    xml_txt = xml_txt.replace(
                        "</w:settings>",
                        '<w:updateFields w:val="true"/></w:settings>',
                        1,
                    )
                data = xml_txt.encode("utf-8")
            zout.writestr(item, data)
    os.replace(tmp_path, docx_path)


def _to_file_url(path: pathlib.Path) -> str:
    return path.resolve().as_uri()


def _wait_for_port(host: str, port: int, timeout_sec: float) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            try:
                sock.connect((host, port))
                return True
            except OSError:
                time.sleep(0.25)
    return False


def _pick_free_port(preferred: int = UNO_PORT) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((UNO_HOST, preferred))
            return preferred
        except OSError:
            sock.bind((UNO_HOST, 0))
            return int(sock.getsockname()[1])


def _make_prop(name: str, value):
    from com.sun.star.beans import PropertyValue

    prop = PropertyValue()
    prop.Name = name
    prop.Value = value
    return prop


def _update_fields_and_indexes(doc, pass_label: str) -> int:
    try:
        doc.getTextFields().refresh()
    except Exception as exc:
        print(f"[UNO] Warning refreshing text fields ({pass_label}): {exc}", file=sys.stderr)

    count = 0
    try:
        indexes = doc.getDocumentIndexes()
        count = indexes.getCount()
        for i in range(count):
            idx = indexes.getByIndex(i)
            idx.update()
    except Exception as exc:
        print(f"[UNO] Warning updating document indexes ({pass_label}): {exc}", file=sys.stderr)

    try:
        doc.reformat()
    except Exception:
        pass
    return count


def export_docx_to_pdf(input_docx: pathlib.Path, output_pdf: pathlib.Path) -> int:
    import uno

    if not input_docx.is_file():
        print(f"ERROR: Input DOCX not found: {input_docx}", file=sys.stderr)
        return 2
    if not pathlib.Path(SOFFICE_EXE).is_file():
        print(f"ERROR: LibreOffice soffice.exe not found: {SOFFICE_EXE}", file=sys.stderr)
        return 2

    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    port = _pick_free_port(UNO_PORT)
    profile_dir = pathlib.Path(tempfile.mkdtemp(prefix="lo_uno_datn_"))
    profile_url = profile_dir.resolve().as_uri()

    cmd = [
        SOFFICE_EXE,
        "--headless",
        "--nologo",
        "--nodefault",
        "--norestore",
        "--nofirststartwizard",
        f"-env:UserInstallation={profile_url}",
        f"--accept=socket,host={UNO_HOST},port={port};urp;StarOffice.ComponentContext",
    ]

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    doc = None
    desktop = None
    try:
        if not _wait_for_port(UNO_HOST, port, CONNECT_TIMEOUT_SEC):
            print(f"ERROR: Timed out waiting for LibreOffice UNO socket on {UNO_HOST}:{port}", file=sys.stderr)
            return 3

        local_ctx = uno.getComponentContext()
        resolver = local_ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.bridge.UnoUrlResolver", local_ctx
        )
        remote_ctx = None
        connect_deadline = time.monotonic() + 15.0
        last_err = None
        while time.monotonic() < connect_deadline:
            try:
                remote_ctx = resolver.resolve(
                    f"uno:socket,host={UNO_HOST},port={port};urp;StarOffice.ComponentContext"
                )
                break
            except Exception as exc:
                last_err = exc
                time.sleep(0.3)

        if remote_ctx is None:
            print(f"ERROR: Failed to resolve UNO context: {last_err}", file=sys.stderr)
            return 4

        desktop = remote_ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.frame.Desktop", remote_ctx
        )

        in_url = _to_file_url(input_docx)
        out_url = _to_file_url(output_pdf)
        load_props = (_make_prop("Hidden", True), _make_prop("UpdateDocMode", 3))
        doc = desktop.loadComponentFromURL(in_url, "_blank", 0, load_props)
        if doc is None:
            print(f"ERROR: LibreOffice failed to load {input_docx}", file=sys.stderr)
            return 5

        # Pass 1: expand fields & TOC/LOF/LOT/LOL indexes
        n_idx_1 = _update_fields_and_indexes(doc, "pass 1")
        # Pass 2: stabilize cross-page numbers after TOC pagination settles
        n_idx_2 = _update_fields_and_indexes(doc, "pass 2")

        # Persist updated caches back into the source .docx
        doc.store()

        # Export to PDF
        export_props = (_make_prop("FilterName", "writer_pdf_Export"),)
        doc.storeToURL(out_url, export_props)

        # Close doc before post-processing word/settings.xml so LibreOffice releases the file lock
        try:
            doc.close(True)
        except Exception:
            try:
                doc.dispose()
            except Exception:
                pass
        doc = None

        # LibreOffice UNO doc.store() drops <w:updateFields w:val="true"/>; re-inject safely.
        _ensure_update_fields_xml(input_docx)

        pdf_size = output_pdf.stat().st_size if output_pdf.exists() else 0
        docx_size = input_docx.stat().st_size if input_docx.exists() else 0
        print(
            f"UNO EXPORT OK: {output_pdf} ({pdf_size:,} bytes) | "
            f"stored_docx={input_docx} ({docx_size:,} bytes) | "
            f"indexes_updated={n_idx_1}/{n_idx_2} | port={port}"
        )
        return 0
    finally:
        if doc is not None:
            try:
                doc.close(True)
            except Exception:
                try:
                    doc.dispose()
                except Exception:
                    pass
        if desktop is not None:
            try:
                desktop.terminate()
            except Exception:
                pass
        if proc.poll() is None:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
        shutil.rmtree(profile_dir, ignore_errors=True)


def main() -> int:
    if len(sys.argv) != 3:
        print(f"Usage: {os.path.basename(sys.argv[0])} <input.docx> <output.pdf>", file=sys.stderr)
        return 1
    return export_docx_to_pdf(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
