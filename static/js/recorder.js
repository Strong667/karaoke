(function () {
  const shell = document.querySelector(".player-shell");
  const button = document.getElementById("record-toggle");
  const result = document.getElementById("record-result");
  if (!shell || !button) return;

  let recorder = null;
  let chunks = [];
  let startedAt = 0;

  button.addEventListener("click", async () => {
    if (recorder && recorder.state === "recording") {
      recorder.stop();
      button.textContent = "Начать запись";
      return;
    }

    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    chunks = [];
    recorder = new MediaRecorder(stream);
    startedAt = Date.now();
    recorder.ondataavailable = (event) => chunks.push(event.data);
    recorder.onstop = async () => {
      stream.getTracks().forEach((track) => track.stop());
      const blob = new Blob(chunks, { type: "audio/webm" });
      const url = URL.createObjectURL(blob);
      result.innerHTML = `<audio controls src="${url}"></audio><a class="button small" download="recording.webm" href="${url}">Скачать</a>`;
      const form = new FormData();
      form.append("track_id", shell.dataset.trackId);
      form.append("duration", Math.round((Date.now() - startedAt) / 1000));
      form.append("file", blob, "recording.webm");
      const res = await fetch("/api/v1/recordings", { method: "POST", body: form });
      if (res.ok) {
        const saved = await res.json();
        result.insertAdjacentHTML("beforeend", `<a class="ghost small" href="${saved.file_path}">Файл сохранен</a>`);
      }
    };
    recorder.start();
    button.textContent = "Остановить запись";
  });
})();
