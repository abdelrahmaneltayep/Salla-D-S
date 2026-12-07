// YouTube (16:9) subtitle overlay, 1920x1080 transparent. Same Manosh pill as subtitle_html.js:
// cream pill, burgundy Nunito Sans 700, {{gold}} word -> terracotta, Arabic runs (e.g. ﷺ) in Amiri.
// Bottom centre (top 902px) so the art above stays clear. Motion is added at composite time.
// Usage: node subtitle_yt.js <out.html> "<text with {{gold}}word{{/gold}}>"
const fs = require('fs'), path = require('path');
const [outPath, rawText] = process.argv.slice(2);
const cssHref = 'file://' + path.resolve(__dirname, 'brand.css');
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const text = esc(rawText)
  .replace(/\{\{gold\}\}/g, '<span class="hl">').replace(/\{\{\/gold\}\}/g, '</span>')
  .replace(/[؀-ۿﭐ-﷿ﹰ-﻿]+(?:\s+[؀-ۿﭐ-﷿ﹰ-﻿]+)*/g, m => `<bdi class="ar" dir="rtl">${m}</bdi>`);
fs.writeFileSync(outPath, `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<link rel="stylesheet" href="${cssHref}">
<style>
  body{width:1920px;height:1080px;position:relative;margin:0;}
  .sub{position:absolute;top:902px;left:160px;right:160px;display:flex;justify-content:center;text-align:center;}
  .cap{display:inline-block;max-width:1400px;background:var(--cream);padding:12px 34px 15px;border-radius:16px;
    border:1.5px solid rgba(76,33,48,.14);}
  .t{font-family:'Nunito Sans';font-weight:700;color:var(--burgundy);font-size:50px;line-height:1.16;letter-spacing:.2px;}
  .t .hl{color:var(--terracotta);}
  .t .ar{font-family:'Amiri';font-weight:700;font-size:.95em;}
</style></head>
<body><div class="sub"><div class="cap"><span class="t">${text}</span></div></div></body></html>`);
console.log('wrote', outPath);
