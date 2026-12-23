(() => {
  'use strict';
  document.querySelectorAll('.flash--approval').forEach(flash => {
    window.setTimeout(() => {
      if (!flash.matches(':focus-within, :hover')) flash.remove();
    }, 3500);
  });
  document.querySelectorAll('[data-flash-dismiss]').forEach(button => {
    button.addEventListener('click', () => {
      const flash = button.closest('.flash');
      flash?.remove();
    });
  });
})();
