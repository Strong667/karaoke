(function () {
  const shell = document.querySelector(".player-shell");
  if (!shell) return;

  const trackId = shell.dataset.trackId;
  const isUser = shell.dataset.user === "1";
  const audio = document.getElementById("karaoke-audio");
  const playPause = document.getElementById("play-pause");
  const restart = document.getElementById("restart");
  const shuffle = document.getElementById("shuffle");
  const volume = document.getElementById("volume");
  const speed = document.getElementById("speed");
  const pitch = document.getElementById("pitch");
  const panel = document.getElementById("lyrics-panel");
  let lrcLines = [];
  let activeIndex = -1;
  let playLogged = false;

  async function loadLyrics() {
    const res = await fetch(`/api/v1/tracks/${trackId}/lyrics`);
    lrcLines = await res.json();
    if (!lrcLines.length) {
      panel.innerHTML = "<p class='muted'>Для этого трека еще нет LRC-текста.</p>";
      return;
    }
    panel.innerHTML = lrcLines.map((line, index) => (
      `<div class="lrc-line" data-index="${index}">${line.line}</div>`
    )).join("");
  }

  function renderActive() {
    const currentMs = audio.currentTime * 1000;
    let nextIndex = 0;
    for (let i = 0; i < lrcLines.length; i += 1) {
      if (lrcLines[i].time_ms <= currentMs) nextIndex = i;
      else break;
    }
    if (nextIndex === activeIndex) return;
    activeIndex = nextIndex;
    panel.querySelectorAll(".lrc-line").forEach((el, index) => {
      el.classList.toggle("active", index === activeIndex);
      el.classList.toggle("next", index === activeIndex + 1);
    });
    panel.querySelector(".lrc-line.active")?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  playPause.addEventListener("click", async () => {
    if (audio.paused) {
      await audio.play();
      playPause.textContent = "⏸";
      if (!playLogged) {
        playLogged = true;
        fetch(`/api/v1/tracks/${trackId}/play`, { method: "POST" });
      }
    } else {
      audio.pause();
      playPause.textContent = "▶";
    }
  });
  restart.addEventListener("click", () => { audio.currentTime = 0; });
  shuffle.addEventListener("click", () => { window.location.href = "/catalog?sort=popular"; });
  volume.addEventListener("input", () => { audio.volume = Number(volume.value) / 100; });
  speed.addEventListener("input", () => { audio.playbackRate = Number(speed.value); pitch.value = 0; });
  pitch.addEventListener("input", () => { audio.playbackRate = Math.pow(2, Number(pitch.value) / 12); speed.value = audio.playbackRate.toFixed(2); });
  audio.addEventListener("timeupdate", () => {
    if (!isUser && audio.currentTime > 30) {
      audio.pause();
      audio.currentTime = 30;
      playPause.textContent = "▶";
    }
    renderActive();
  });
  audio.addEventListener("pause", () => { playPause.textContent = "▶"; });
  audio.volume = 0.8;
  loadLyrics();
})();
