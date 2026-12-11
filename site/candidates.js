const candidateStatus = document.getElementById('candidate-status');
const candidateForm = document.getElementById('candidate-form');
const candidateOptions = document.getElementById('candidate-options');
const candidateSubmit = candidateForm.querySelector('button');
const candidateFieldset = candidateForm.querySelector('fieldset');
const candidateHelp = document.getElementById('candidate-help');

async function showCandidates() {
  const response = await fetch('candidates.json', {cache: 'no-store'});
  if (!response.ok) throw new Error('Candidate file unavailable');
  const issue = await response.json();
  if (!issue) {
    candidateStatus.textContent = '下一期候選尚未公布。';
    return;
  }

  const {date, closesAt, items} = issue;
  const deadline = Date.parse(closesAt);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isFinite(deadline)
    || !Array.isArray(items) || items.length !== 6
    || !items.every((item, index) => item?.id === `N0${index + 1}`
      && typeof item.title === 'string' && item.title.trim())) {
    throw new Error('Invalid candidate file');
  }

  const choices = items.map(({id, title}) => {
    const label = document.createElement('label');
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.value = id;
    label.append(checkbox, `${id}｜${title}`);
    candidateOptions.append(label);
    return checkbox;
  });

  function refreshSelection() {
    const closed = Date.now() >= deadline;
    const selected = choices.filter(choice => choice.checked);
    candidateStatus.textContent = closed
      ? `${date} 出刊候選｜選稿已截止`
      : `${date} 出刊候選｜台北時間 23:30 截止`;
    for (const choice of choices) {
      choice.disabled = closed || (selected.length >= 2 && !choice.checked);
    }
    candidateSubmit.disabled = closed || selected.length !== 2;
    return candidateSubmit.disabled ? [] : selected;
  }

  candidateForm.addEventListener('change', refreshSelection);
  candidateForm.addEventListener('submit', event => {
    event.preventDefault();
    const selected = refreshSelection();
    if (selected.length !== 2) return;
    const issueUrl = new URL('https://github.com/j225372000/morning-report-pages/issues/new');
    issueUrl.searchParams.set('title', `早報選稿 ${date}`);
    issueUrl.searchParams.set('body', `出刊日：${date}\n選號：${selected.map(choice => choice.value).join('＋')}`);
    location.assign(issueUrl);
  });
  candidateFieldset.hidden = false;
  candidateFieldset.disabled = false;
  candidateHelp.textContent = '請用 j225372000 帳號在 GitHub 確認建立 Issue，才算完成選稿。';
  refreshSelection();
  const delay = deadline - Date.now();
  if (delay > 0 && delay <= 2_147_483_647) setTimeout(refreshSelection, delay);
}

showCandidates().catch(() => {
  candidateStatus.textContent = '無法載入候選新聞，請稍後重新整理。';
});
