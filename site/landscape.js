// A decorative wireframe landscape, independent of the study data.
// Draw rows back to front so nearer ridges hide the lines behind them.
const canvas = document.querySelector(".landscape canvas");
const ctx = canvas.getContext("2d");
const W = 840, H = 470;
const ink = "#234fe3";

function point(x, z) {
  const peak = (a,b,u,v) => Math.exp(-(((x-a)/u)**2 + ((z-b)/v)**2));
  const wave = 12 * Math.sin(x / 55 + z * 9) + 8 * Math.sin(x / 92 - z * 12);
  const height = 224*peak(453,.47,111,.239) + 155*peak(686,.23,134,.216)
    + 106*peak(222,.57,121,.23) + 110*peak(820,.83,202,.236)
    + 70*peak(604,.78,141,.19) + 48*peak(248,.92,152,.18) + wave;
  return [x + (z-.5)*177, 210 + z*245 - height];
}

function draw() {
  const scale = Math.min(3, Math.max(1.5, devicePixelRatio));
  canvas.width = W * scale;
  canvas.height = H * scale;
  ctx.setTransform(scale,0,0,scale,0,0);
  ctx.fillStyle = "#8da5e5";
  for (let x=0; x<W; x+=22) for (let y=10; y<H; y+=22) {
    ctx.fillRect(x,y,1.3,1.3);
  }
  const depth = ctx.createLinearGradient(0, 92, 0, 445);
  depth.addColorStop(0, "#e0eaff");
  depth.addColorStop(.48,"#eef3ff");
  depth.addColorStop(1,"#fcfcfa");
  const line = ctx.createLinearGradient(80,0,690,0);
  line.addColorStop(0,"#a6bdfb");
  line.addColorStop(.5,"#3465ed");
  line.addColorStop(1,"#163ede");
  const row = z => Array.from({length:139}, (_,i)=>point(i*8-120,z));
  let prev = row(0);
  for (let i=1; i<=69; i++) {
    const next = row(i/69);
    ctx.beginPath();
    prev.forEach(p=>ctx.lineTo(...p));
    for (let j=next.length-1; j>=0; j--) ctx.lineTo(...next[j]);
    ctx.closePath();
    ctx.fillStyle = depth;
    ctx.fill();
    ctx.lineWidth = .83;
    ctx.strokeStyle = line;
    ctx.beginPath();
    next.forEach(p=>ctx.lineTo(...p));
    for (let j=0; j<prev.length; j++) {
      ctx.moveTo(...prev[j]);
      ctx.lineTo(...next[j]);
    }
    ctx.stroke();
    prev=next;
  }
  for (const [x,z,l] of [[228,.56,62],[455,.477,53],[617,.77,82],[695,.237,44]]) {
    const [a,b] = point(x,z);
    ctx.lineWidth = 1.2;
    ctx.strokeStyle = ink;
    ctx.setLineDash([3,4]);
    ctx.beginPath();
    ctx.moveTo(a,b-l);
    ctx.lineTo(a,b);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.lineWidth = 2;
    ctx.fillStyle = ink;
    ctx.strokeStyle = "#fff";
    ctx.beginPath();
    ctx.arc(a,b,5.6,0,Math.PI*2);
    ctx.fill();
    ctx.stroke();
    ctx.fillRect(a-2,b-l-2,4,4);
  }
}
if (ctx) draw();
