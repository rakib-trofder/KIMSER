document.getElementById("theme-toggle").onclick = () => {
  const theme = document.documentElement.getAttribute("data-bs-theme");
  const newTheme = theme === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-bs-theme", newTheme);
};