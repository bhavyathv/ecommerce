const toggle = document.getElementById("menuToggle");
const nav = document.getElementById("navLinks");
if (toggle && nav) toggle.addEventListener("click", () => nav.classList.toggle("open"));
document.querySelectorAll(".flash").forEach((item) => {
  setTimeout(() => { item.style.opacity = "0"; item.style.transform = "translateY(-5px)"; }, 4500);
  setTimeout(() => item.remove(), 5000);
});