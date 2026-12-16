// A failed POST may already have changed the device. Only retry an unsupported route.
window.postVoiceCommand = async function postVoiceCommand(payload, onMeta, onAudio) {
  const request = {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  };
  const canStream = typeof ReadableStream !== "undefined" && typeof TextDecoder !== "undefined";
  let response = canStream ? await fetch("/api/voice_command_stream", request) : null;
  const contentType = response?.headers?.get("content-type") || "";
  if (!contentType.includes("application/x-ndjson")) {
    if (!response || [404, 405, 501].includes(response.status)) {
      response = await fetch("/api/voice_command", request);
    }
    const data = await response.json();
    onMeta(data, response);
    return { data, response, streamed: false };
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  let data;
  let allowAudio = false;
  let done = false;

  function dispatch(line) {
    if (!line.trim() || done) return;
    const event = JSON.parse(line);
    if (event.type === "meta" && !data) {
      const { type, ...meta } = event;
      data = meta;
      allowAudio = onMeta(data, response) && payload.play_audio !== false && data.play_audio !== false;
    } else if (event.type === "audio_chunk" && allowAudio && event.pcm24k_b64) {
      const av = String(event.audio_voice || event.voice_name || "").trim();
      if (!av || av.toLowerCase() === "aoede") {
        onAudio(event.pcm24k_b64, event);
      }
    } else if (event.type === "done") {
      done = true;
      if (data && event.audio_source) data.audio_source = event.audio_source;
    }
  }

  try {
    while (!done) {
      const part = await reader.read();
      pending += decoder.decode(part.value, { stream: !part.done });
      const lines = pending.split("\n");
      pending = lines.pop();
      for (const line of lines) dispatch(line);
      if (part.done) {
        dispatch(pending);
        break;
      }
    }
  } catch (error) {
    if (!data) throw error;
    // A broken audio stream cannot undo a command acknowledged by the server.
    console.warn("Voice audio interrupted", error);
  } finally {
    reader.releaseLock();
  }
  if (!data) throw new Error("Missing voice command result");
  return { data, response, streamed: true };
};
