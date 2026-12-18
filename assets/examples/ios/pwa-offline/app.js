// 메모는 localStorage에 둔다. 서비스 워커는 화면 파일만 저장하고, 데이터는 건드리지 않는다.
const KEY = 'notes';
const list = document.querySelector('#notes');
const status = document.querySelector('#status');

function load() { return JSON.parse(localStorage.getItem(KEY) ?? '[]'); }
function render() {
  list.replaceChildren(...load().map((text) => {
    const li = document.createElement('li');
    li.textContent = text;
    return li;
  }));
}

document.querySelector('#note-form').addEventListener('submit', (event) => {
  event.preventDefault();
  const input = document.querySelector('#note');
  localStorage.setItem(KEY, JSON.stringify([input.value, ...load()]));
  input.value = '';
  render();
});

function showOnline() { status.textContent = navigator.onLine ? '온라인' : '오프라인 (저장된 화면으로 동작 중)'; }
addEventListener('online', showOnline);
addEventListener('offline', showOnline);

if ('serviceWorker' in navigator) {
  const registration = await navigator.serviceWorker.register('/sw.js');
  // 새 버전이 설치되면 waiting 상태로 남는다. 여기서는 사용자가 다시 열 때 바뀌도록 두고 알리기만 한다.
  registration.addEventListener('updatefound', () => {
    document.querySelector('#sw-version').textContent = '새 버전을 받았습니다. 앱을 모두 닫았다가 다시 열면 적용됩니다.';
  });
}

render();
showOnline();
