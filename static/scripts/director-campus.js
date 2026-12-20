document.querySelectorAll('.dh-table tbody tr').forEach(row => {
  const summary = row.querySelector('.dh-campus-actions summary');
  if (!summary) return;
  row.addEventListener('click', event => {
    if (event.target.closest('a, details, button') || window.getSelection()?.toString()) return;
    summary.click();
  });
});
