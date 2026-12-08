// Espacio para interacciones del frontend. El flujo principal usa formularios HTML y Flask.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll('input[type="number"]').forEach((input) => {
    input.addEventListener("change", () => {
      if (input.min && Number(input.value) < Number(input.min)) input.value = input.min;
    });
  });
});
