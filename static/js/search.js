document.querySelectorAll("[data-live-search]").forEach((form) => {
  const input = form.querySelector("input[type='search']");
  const box = form.querySelector(".search-results");
  let timer = 0;

  input?.addEventListener("input", () => {
    clearTimeout(timer);
    const q = input.value.trim();
    if (q.length < 2) {
      box.hidden = true;
      box.innerHTML = "";
      return;
    }
    timer = setTimeout(async () => {
      const res = await fetch(`/api/v1/tracks?q=${encodeURIComponent(q)}`);
      const tracks = await res.json();
      box.innerHTML = tracks.slice(0, 6).map((track) => (
        `<a href="/player/${track.id}">${track.title}<br><small>${track.artist_name || ""}</small></a>`
      )).join("") || "<a>Ничего не найдено</a>";
      box.hidden = false;
    }, 180);
  });
});

document.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-favorite]");
  if (!button) return;
  await fetch(`/api/v1/favorites/${button.dataset.favorite}`, { method: "POST" });
  button.textContent = "Добавлено";
});
