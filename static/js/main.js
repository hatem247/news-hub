const themeButton = document.getElementById("themeToggle");
const savedTheme = localStorage.getItem("newshub-theme");
if (savedTheme === "dark") document.body.classList.add("dark");
if (themeButton) {
  themeButton.addEventListener("click", () => {
    document.body.classList.toggle("dark");
    localStorage.setItem("newshub-theme", document.body.classList.contains("dark") ? "dark" : "light");
  });
}
