const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const icon = name => '<svg aria-hidden="true"><use href="#'+name+'"/></svg>';
const count = n => n.toLocaleString("en-US");
const decimal = n => n.toFixed(2);
const pressed = (group, active) => $$(group+" button").forEach(b => {
  b.setAttribute("aria-pressed", String(b===active));
});

// The public report is built entirely from trusted local data modules.
function table({caption, columns, rows}) {
  return `<div class="overflow" tabindex="0" role="region" aria-label="Comparison table">
    <table><caption>${caption}</caption>
    <thead><tr>${columns.map(c => `<th scope="col">${c}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(([first,...cells]) => `<tr><th scope="row">${first}</th>${cells.map(v=>`<td>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

export { $, $$, icon, count, decimal, pressed, table };

const current = $("main > section").id;
const base = current === "overview" ? "./" : "../";
const pages = [
  ["overview", "", "Overview"],
  ["methodology", "methodology/", "Methodology"],
  ["models", "comparison/", "Models"],
  ["phases", "research/", "Research phases"],
  ["hardware", "hardware/", "Hardware"],
  ["conclusion", "conclusion/", "Conclusion"]
];

document.body.insertAdjacentHTML("afterbegin", `
  <svg class="symbols" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">
    <symbol id="right" viewBox="0 0 24 24"><path d="M4 12h16m-7-7 7 7-7 7"/></symbol>
    <symbol id="external" viewBox="0 0 24 24"><path d="M5 19 19 5M6 5h13v13"/></symbol>
    <symbol id="chevron" viewBox="0 0 24 24"><path d="m9 5 7 7-7 7"/></symbol>
    <symbol id="book" viewBox="0 0 24 24"><path d="M12 6c-3-2-7-2-10-1v14c3-1 7-1 10 1 3-2 7-2 10-1V5c-3-1-7-1-10 1Zm0 0v14"/></symbol>
    <symbol id="chip" viewBox="0 0 24 24"><rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3M9 9h6v6H9z"/></symbol>
    <symbol id="conversation" viewBox="0 0 24 24"><path d="M16 14H9l-5 4v-4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2ZM10 18h6l4 3v-3a2 2 0 0 0 2-2V9M6 8h8"/></symbol>
    <symbol id="target" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="5.5"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/></symbol>
    <symbol id="menu" viewBox="0 0 24 24"><path d="M2 6h20M2 12h20M2 18h20"/></symbol>
    <symbol id="close" viewBox="0 0 24 24"><path d="m5 5 14 14M5 19 19 5"/></symbol>
    <symbol id="token-stack" viewBox="0 0 24 24"><ellipse cx="12" cy="6" rx="9" ry="3.5"/><path d="M3 6v12c0 4.6 18 4.6 18 0V6M3 12c0 4.6 18 4.6 18 0"/></symbol>
    <symbol id="gh" viewBox="0 0 24 24"><path fill="currentColor" stroke="none" d="M12 .5a12 12 0 0 0-3.8 23.38c.6.11.82-.26.82-.58v-2.24c-3.34.72-4.04-1.42-4.04-1.42-.54-1.4-1.33-1.76-1.33-1.76-1.09-.75.08-.74.08-.74 1.21.09 1.85 1.25 1.85 1.25 1.07 1.84 2.81 1.31 3.5 1 .1-.78.42-1.31.76-1.61-2.67-.3-5.47-1.34-5.47-5.94 0-1.31.47-2.38 1.24-3.22-.12-.3-.54-1.53.12-3.18 0 0 1.01-.32 3.3 1.23a11.5 11.5 0 0 1 6.01 0c2.29-1.55 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18a4.62 4.62 0 0 1 1.24 3.22c0 4.61-2.81 5.63-5.49 5.93.43.37.82 1.11.82 2.24v3.29c0 .32.22.69.83.58A12 12 0 0 0 12 .5Z"/></symbol>
  </svg>
`);
$("header").innerHTML = `
    <div class="wrap header-bar">
      <a class="brand" href="${base}"><img src="${base}mark.svg" width="32" height="32" alt="">Local Models</a>
      <nav id="navigation" aria-label="Report">
        ${pages.map(([id,path,title]) =>
          `<a data-page="${id}" href="${base+path}"${id===current?' aria-current="page"':""}>${title}</a>`
        ).join("")}
      </nav>
      <a class="github" href="https://github.com/MichaelWDanko/models" target="_blank" rel="noopener" aria-label="View project on GitHub (opens a new tab)">
        <svg><use href="#gh"/></svg><span>GitHub</span><svg><use href="#external"/></svg>
      </a>
      <button class="menu-button" aria-controls="navigation" aria-expanded="false" aria-label="Toggle navigation"><svg><use href="#menu"/></svg></button>
    </div>
`;
$("footer").innerHTML = `<div class="wrap"><a class="brand" href="${base}"><img src="${base}mark.svg" width="26" height="26" alt="">Local Models</a><span>December 2026 · Synthetic benchmarks</span><a class="text-link" href="https://michaelwdanko.com/">More from Michael W. Danko <svg aria-hidden="true"><use href="#external"/></svg></a><a class="text-link" href="https://github.com/MichaelWDanko/models">GitHub repository <svg><use href="#external"/></svg></a></div>`;

const toggle=$(".menu-button");
function menu(open) {
  toggle.setAttribute("aria-expanded",String(open));
  $("#navigation").classList.toggle("open",open);
  toggle.querySelector("use").setAttribute("href",open?"#close":"#menu");
}
toggle.addEventListener("click",()=>menu(toggle.getAttribute("aria-expanded")!=="true"));
document.addEventListener("click",e=>{if (!toggle.contains(e.target)) menu(false)});
document.addEventListener("keydown",e=>{
  if(e.key==="Escape" && toggle.getAttribute("aria-expanded")==="true"){menu(false);toggle.focus()}
});
