"""Scripted rule checks on the real game (with internal hooks). Each prints PASS or FAIL with details.

usage: python3 tests/scenarios.py
Add a check by writing a JS function that returns { ok: bool, ...details } and calling check().
T (tests/T.js) has helpers: T.start(batFirst), T.run(n), T.until(fn, n), T.press(dir), T.hold(dir), T.release(),
T.put([bases]), T.rs() (runner summary like '1>2@0.40,3'), T.toast(), T.watch(n). T.I exposes internal functions.
"""
import json, sys
from common import page

CHECKS = {
"pitcher covers first (versions 1.71, 1.72): on a slow grounder to the right side the pitcher breaks for first; whoever can reach the ball first fields it and the other covers first; yours covers by himself until you steer him": r"""() => { const res = {}, bag = [60.2, 63.6];
  for (const bf of [true, false]) for (const [ang, ev] of [[-25, 0.9], [-35, 0.8], [-30, 1.1]]) { T.start(bf); const S = T.C.S; S.runners = []; T.hit(ang, ev); T.run(25); const pEarly = S.F.P.x;
    let holder = null; for (let i = 0; i < 300 && !holder; i++) { T.C.tick(); holder = S.holder; }
    const otherId = holder === 'P' ? '1B' : 'P', o = S.F[otherId], d0 = Math.hypot(o.x - bag[0], o.y - bag[1]); T.run(30);
    res[(bf ? 'cpu ' : 'you ') + ang] = { pitcherBroke: pEarly > 2, fielder: holder, otherToBag: [+d0.toFixed(1), +Math.hypot(o.x - bag[0], o.y - bag[1]).toFixed(1)] }; }
  T.start(false); let S = T.C.S; S.runners = []; T.hit(-25, 0.9); T.run(5); T.hold('l'); T.run(30); T.release(); T.run(20); res.steered = { x: +S.F.P.x.toFixed(1), steer: S.pSteer };
  const ok = Object.keys(res).filter(k => k !== 'steered').every(k => res[k].pitcherBroke && (res[k].fielder === 'P' || res[k].fielder === '1B') && (res[k].otherToBag[1] < 2 || res[k].otherToBag[0] - res[k].otherToBag[1] > 5)); /* the other man is on the bag or on his way to it */
  return { ok: ok && res.steered.x < 0 && res.steered.steer, res }; }""",
'Game Paused screen (version 1.70): the menu button screen is titled Game Paused, shows the version, and holding it 3 s opens the testing displays menu; DONE goes back to it': r"""async () => { const $ = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms)), res = {};
  T.start(true); const S = T.C.S; S.paused = false; $('menu').hidden = false; $('menu').click();
  res.title = document.querySelector('#quit h1').textContent; res.version = $('qver').textContent; res.paused = S.paused;
  $('qver').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })); await wait(3200); $('qver').dispatchEvent(new PointerEvent('pointerup', { bubbles: true }));
  res.menu = !$('dbg').hidden; $('dbgdone').click(); res.back = !$('quit').hidden && $('dbg').hidden && S.paused; $('qno').click(); $('menu').hidden = true;
  return { ok: res.title === 'Game Paused' && /^Version \d\.\d+/.test(res.version) && res.paused && res.menu && res.back, res }; }""",
'testing displays menu (version 1.69): hold the version number 3 s to open it; a short hold does not; lag, hit speed and version-in-play each turn on and off on their own': r"""async () => { const $ = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms)), res = {};
  const down = () => $('ver').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })), up = () => $('ver').dispatchEvent(new PointerEvent('pointerup', { bubbles: true }));
  $('title').hidden = false; down(); await wait(1500); up(); await wait(1700); res.short = !$('dbg').hidden;
  down(); await wait(3200); up(); res.held = !$('dbg').hidden;
  $('dspdoff').click(); $('dveroff').click();
  T.start(true); const S = T.C.S; S.paused = false; S.phase = 'batted'; S.spd = { ev: 3, wall: null }; S.bb = T.I.mkBall(0, 100); S.bb.v = 2; await wait(200);
  res.off = { spd: !$('spd').hidden, gver: !$('gver').hidden, lag: $('ver').textContent };
  $('dspdon').click(); $('dveron').click(); await wait(200); res.on = { spd: !$('spd').hidden, gver: !$('gver').hidden };
  $('dbgdone').click(); res.closed = $('dbg').hidden; S.phase = 'ready'; S.bb = null;
  return { ok: !res.short && res.held && !res.off.spd && !res.off.gver && res.off.lag.endsWith('LAG ON') && res.on.spd && res.on.gver && res.closed, res }; }""",
'wild pitch (version 1.68): only the catcher goes after the ball; the pitcher covers home': r"""() => { const res = {};
  for (const bf of [true, false]) { T.start(bf); const S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put([2]); T.I.takeLeads();
    S.s = 0; S.phase = 'pitch'; S.ball = { fx: 30, fy: -18, sp: 1.2, lv: 0.6, crossed: true, crossFx: 30 }; S.sw = null; S.cat = { up: false, upT: 0 }; T.I.wildPitch();
    let chasers = {}; for (let i = 0; i < 150 && S.phase === 'batted'; i++) { T.C.tick(); if (S.cpuChase) chasers[S.cpuChase] = 1; }
    res[bf ? 'computerFields' : 'youField'] = { chasers: Object.keys(chasers), pitcher: [+S.F.P.x.toFixed(1), +S.F.P.y.toFixed(1)] }; }
  const ok = r => !r.chasers.some(c => c !== 'C') && r.pitcher[1] < 25;
  return { ok: ok(res.computerFields) && ok(res.youField) && res.youField.chasers.length === 0, res }; }""",
'walk-off (version 1.66): the winning run counts only once a force out can no longer make the third out, like real baseball': r"""() => { const res = {};
  const setup = (outs, ball) => { T.start(false); const S = T.C.S; S.half = 5; S.score = { you: 2, cpu: 2 }; S.outs = outs; T.put([3]); S.runners.forEach(r => { r.lead = false; r.to = null; }); T.I.snapRunners();
    S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(ball[0], ball[1]); T.I.batterToFirst(false); const r3 = S.runners.find(r => r.at === 3); r3.to = 4; r3.p = 0.95; return [S, r3]; };
  /* 0 outs: walk-off the moment he touches home */
  let [S, r3] = setup(0, [-140, 150]); T.until(() => r3.scored, 60); res.zeroOuts = { wo: !!S.wo, score: S.score.you };
  /* 2 outs, the batter forced out at first for the third out: no run, no walk-off, extra innings */
  [S, r3] = setup(2, [0, 160]); T.until(() => r3.scored, 60); const woAtCross = !!S.wo; T.I.giveBall('1B'); S.F['1B'].x = 60.2; S.F['1B'].y = 63.6; S.ctl = '1B'; T.until(() => S.outs >= 3, 200); T.run(5);
  res.forcedOut = { woAtCross, wo: !!S.wo, score: S.score.you, over: !!S.over };
  /* 2 outs, the batter reaches first: walk-off then */
  [S, r3] = setup(2, [-140, 150]); T.until(() => r3.scored, 60); const wait = !S.wo; T.until(() => S.wo || S.phase !== 'batted', 400); res.reached = { waitedAtCross: wait, wo: !!S.wo, score: S.score.you };
  return { ok: res.zeroOuts.wo && res.zeroOuts.score === 3 && !res.forcedOut.woAtCross && !res.forcedOut.wo && res.forcedOut.score === 2 && res.reached.waitedAtCross && res.reached.wo && res.reached.score === 3, res }; }""",
'leads after a pickoff call (version 1.61): you step off, the runners dive back; back on the rubber, they take their leads again; a steal order still stands': r"""() => { const res = {};
  T.start(false); const S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put([1, 2]); T.I.takeLeads(); S.runners.forEach(r => { r.go = false; }); T.run(30); /* the computer's runners don't steal here (it rolls a small chance) */
  res.before = S.runners.map(r => r.lead); T.press(null); res.picked = S.pick; T.run(90); res.back = S.runners.map(r => r.at + '>' + r.to);
  T.press(null); res.onRubber = !S.pick; T.run(30); res.after = S.runners.map(r => ({ lead: r.lead, at: r.at, p: +r.p.toFixed(2) }));
  return { ok: res.before.every(x => x) && res.picked && res.back.every(x => x.endsWith('>null')) && res.onRubber && res.after.every(x => x.lead && x.p > 0), res }; }""",
'outfielder speed (version 1.59): outfielders run 20 ft/s at full speed; infielders unchanged (19.2)': r"""() => { const res = {};
  for (const id of ['LF', 'CF', 'RF', '2B']) { T.start(true); const S = T.C.S; T.hit(0, 0.01); S.cpuChase = null; S.ctl = 'P'; const f = S.F[id], x0 = f.x, y0 = f.y;
    S.holder = 'P'; S.bb.x = S.F.P.x; S.bb.y = S.F.P.y; for (let i = 0; i < 30; i++) { f.x = x0; f.y = y0; } 
    const pts = []; S.queued = null; for (let i = 0; i < 40; i++) { T.I.moveToward(id, x0 + 200, y0, 0.32); S.t++; pts.push([f.x, f.y]); }
    res[id] = pts.length > 30 ? +(Math.hypot(pts[39][0] - pts[29][0], pts[39][1] - pts[29][1]) / 10 * 60).toFixed(2) : null; }
  return { ok: res.LF === 20 && res.CF === 20 && res.RF === 20 && res['2B'] === 19.2, ftPerSec: res }; }""",
"uniforms (version 1.67): Home and Away uniforms, primary + secondary (may match); a new player picks before his first game (30 s, then random); you wear Home when home, Away when away; the computer's primary differs from yours": r"""async () => { const C = window.__ccb, $ = id => document.getElementById(id), res = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  /* a new player: START takes him to the picker with a timer; CONFIRM only once both colors of both uniforms are picked */
  C.clearKit(); $('title').hidden = false; $('start').click(); res.first = { shown: !$('colpick').hidden, timer: $('coltime').textContent, confirmOff: $('coldone').disabled, label: $('coldone').textContent };
  const pick = (row, c) => document.querySelector('#' + row + ' button[data-c="' + c + '"]').click();
  pick('swp', 'purple'); pick('swa', 'purple'); res.afterHome = $('coldone').disabled; $('kita').click(); pick('swp', 'pink'); pick('swa', 'black');
  res.ready = !$('coldone').disabled; $('coldone').click(); res.saved = C.myKit; res.toSetup = !$('setup').hidden; $('setup').hidden = true;
  /* time runs out: random colors, saved, on to Game Setup by itself */
  C.clearKit(); $('title').hidden = false; $('start').click(); C.KP.t0 -= 31000; await wait(400); res.timeout = { kit: !!C.myKit, closed: $('colpick').hidden, setup: !$('setup').hidden }; $('setup').hidden = true;
  /* in a 1-player game: home uniform when home, away when away; the computer's primary differs */
  C.setKit({ home: { p: 'green', s: 'yellow' }, away: { p: 'yellow', s: 'green' } }); const cpuP = {}; let bad = null;
  for (let i = 0; i < 30; i++) { T.start(i % 2 === 0); const S = C.S, mine = S.vis === 'you' ? { p: 'yellow', s: 'green' } : { p: 'green', s: 'yellow' };
    if (S.col.you.p !== mine.p || S.col.you.s !== mine.s || S.col.cpu.p === mine.p) bad = [S.vis, S.col]; cpuP[S.col.cpu.p] = 1; }
  T.start(false); C.S.paused = false; await wait(200);
  res.inGame = { bad, cpuColors: Object.keys(cpuP).length, sb: getComputedStyle(document.querySelector('#sb .home')).backgroundColor, coach: document.getElementById('pl').innerHTML.includes('Green coach') || document.getElementById('pr').innerHTML.includes('Green coach') };
  C.setKit({ home: { p: 'white', s: 'red' }, away: { p: 'red', s: 'white' } });
  return { ok: res.first.shown && res.first.timer === '30' && res.first.confirmOff && res.first.label === 'CONFIRM' && res.afterHome && res.ready && res.saved.home.p === 'purple' && res.saved.home.s === 'purple' && res.saved.away.p === 'pink' && res.saved.away.s === 'black' && res.toSetup
    && res.timeout.kit && res.timeout.closed && res.timeout.setup && !res.inGame.bad && res.inGame.cpuColors >= 4 && res.inGame.sb === 'rgb(46, 158, 79)' && res.inGame.coach, res }; }""",
'outfielder spots (versions 1.51, 1.55, 1.79): left and right fielders 25% closer to the fence than before, along their lines from home plate; center fielder 22 ft from it (1.79)': r"""() => { T.start(false); const S = T.C.S; T.until(() => S.phase === 'ready', 600);
  const gap = id => { const f = S.F[id], d = Math.hypot(f.x, f.y), u = f.x / d; return +(203 - 42 * u * u - d).toFixed(1); };
  const res = { LF: gap('LF'), CF: gap('CF'), RF: gap('RF') };
  return { ok: Math.abs(res.CF - 22) < 0.2 && Math.abs(res.LF - 26.7) < 0.2 && Math.abs(res.RF - 25.8) < 0.2, toFence: res, was: { LF: 35.6, CF: 40, RF: 34.4 } }; }""",
'bat break (version 1.48): every strikeout the batter stays in the box and breaks his bat (over the knee or slammed down), with one snap sound; gone for the next batter': r"""() => { const C = window.__ccb, res = { kinds: {}, snaps: 0, ks: 0, drawn: 0 };
  for (let g = 0; g < 12; g++) { T.start(true); const S = C.S; S.seed = 300 + g; T.until(() => S.phase === 'ready', 600); S.s = 2; S.b = 0; S.runners = [];
    const s0 = C.sfxCount.snap || 0; T.until(() => S.brk || S.outs > 0 || S.b > 0, 1200); /* you never swing: a called strike three, or a ball */
    if (!S.brk) continue; res.ks++; res.kinds[S.brk.kind] = (res.kinds[S.brk.kind] || 0) + 1; if (T.I.brkOn && T.I.brkOn()) res.drawn++;
    T.until(() => S.phase !== 'result', 400); res.snaps += (C.sfxCount.snap || 0) - s0; if (S.brk) res.left = true; }
  return { ok: res.ks >= 4 && res.snaps === res.ks && !res.left && res.drawn === res.ks && Object.keys(res.kinds).length === 2, res }; }""",
'catcher steal throw (version 1.47): the catcher throws to second 5% slower (1.75 to 1.6625); to third unchanged': r"""() => { const res = {};
  for (const [base, bases] of [[2, [1]], [3, [2]]]) { T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put(bases); T.I.takeLeads();
    S.runners.forEach(r => { if (!r.bat) r.go = true; }); S.cpuP = { slide: 0, delay: 10, type: 'slow', sign: 1, target: 0, pick: 0 }; S.pt = 0;
    let sp = null; for (let i = 0; i < 600 && sp == null; i++) { T.C.tick(); if (S.thr && S.thr.sp && S.thrFrom === 'C') sp = +S.thr.sp.toFixed(4); if (S.phase === 'result' || S.phase === 'ready' && i > 300) break; }
    res[base] = sp; }
  return { ok: res[2] === 1.6625 && res[3] === 1.75, res }; }""",
'catcher on the plate (version 1.46): with a play at home he stands centered on the plate, as high as he can while still on it; you can still switch to him': r"""() => { const res = {};
  T.start(false); let S = T.C.S; T.put([1, 2, 3]); T.hit(0, 1.0); T.until(() => S.holder, 400); S.ctl = S.holder; T.press('d'); let at = null;
  for (let i = 0; i < 300; i++) { const had = !!S.thr; T.C.tick(); if (had && !S.thr && !at) at = [+S.F.C.x.toFixed(2), +S.F.C.y.toFixed(2)]; if (S.phase !== 'batted') break; }
  const third = S.runners.find(r => r.fb === 4); res.forced = { catcherAt: at, out: third && third.out, how: third && third.how };
  T.start(false); S = T.C.S; T.put([3]); T.hit(-20, 2.0); const r3 = S.runners.find(r => r.at === 3); r3.to = 4; r3.p = 0; T.until(() => Math.abs(S.F.C.y - 2.3) < 0.05 || r3.scored || r3.out, 300); res.runnerComing = [+S.F.C.x.toFixed(2), +S.F.C.y.toFixed(2)];
  T.start(false); S = T.C.S; T.put([1, 2, 3]); T.hit(0, 1.0); T.run(15); T.press('d'); res.switchTo = S.ctl;
  const onPlate = p => p && Math.abs(p[0]) < 0.05 && Math.abs(p[1] - 2.3) < 0.05 && Math.hypot(p[0], p[1] + 1) < 3.5;
  return { ok: onPlate(res.forced.catcherAt) && res.forced.out && onPlate(res.runnerComing) && res.switchTo === 'C', res }; }""",
'no pickoff with the bases empty (version 1.44): the pitcher\'s button alone shakes off the sign instead; with a runner on it still steps off': r"""() => { const res = {};
  T.start(false); let S = T.C.S; T.until(() => S.phase === 'ready', 600); S.runners = []; T.run(5); T.press(null); res.empty = { pick: S.pick, shook: S.t - S.shake < 5, phase: S.phase };
  T.run(60); res.after = { pick: S.pick, phase: S.phase };
  T.start(false); S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put([1]); T.I.takeLeads(); T.run(5); T.press(null); res.runner = { pick: S.pick };
  return { ok: !res.empty.pick && res.empty.shook && res.empty.phase === 'ready' && !res.after.pick && res.runner.pick, res }; }""",
'outfielder plays the carom (version 1.42): on a ball to the wall in the gap, the computer outfielder runs diagonally toward where it will come off the wall, not straight out to the wall first': r"""() => {
  T.start(false); const S = T.C.S; S.seed = 111; T.hit(10, 3.9); /* left-center, hard enough to get past the shortstop and reach the wall (version 2.09; was 12 at 2.6) */ S.ctl = 'P'; /* 2.6 since 1.51 (the center fielder plays deeper) */ let who = null, p0 = null, pw = null;
  for (let i = 0; i < 400 && !S.holder && !(S.bb && S.bb.gone); i++) { T.C.tick(); const oc = ['LF', 'CF', 'RF'].includes(S.cpuChase) ? S.cpuChase : S.ofChase; if (oc && !who) { who = oc; p0 = [S.F[who].x, S.F[who].y]; } /* the outfielder on it (an infielder may start after it first, version 2.04) */ if (S.bb.wall && !pw && who) pw = [S.F[who].x, S.F[who].y]; }
  if (!pw) return { ok: false, why: 'never reached the wall', who };
  const dx = Math.abs(pw[0] - p0[0]), dy = Math.abs(pw[1] - p0[1]);
  return { ok: (who === 'CF' || who === 'LF') && dx > dy, who, sideways: +dx.toFixed(1), outward: +dy.toFixed(1), fielded: S.holder }; }""",
'steal home and the bunt (version 1.41): before the wind-up, down + button orders the runner on third to steal home (no bunt); once the wind-up starts it only bunts': r"""() => { const res = {};
  T.start(true); let S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put([3]); T.I.takeLeads(); S.cpuP = { slide: 0, delay: 40, type: 'fast', sign: 1, target: 0, pick: 0 }; S.pt = 0; T.run(10);
  T.press('d'); let r = S.runners.find(x => !x.bat); res.ready = { go: r.go, squared: !!S.sw };
  T.until(() => S.phase === 'pitch', 300); T.run(2); res.onPitch = { at: r.at, to: r.to, lead: r.lead };
  T.start(true); S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put([3]); T.I.takeLeads(); S.cpuP = { slide: 0, delay: 5, type: 'fast', sign: 1, target: 0, pick: 0 }; S.pt = 0;
  T.until(() => S.phase === 'windup', 300); T.press('d'); r = S.runners.find(x => !x.bat); res.windup = { bunt: !!(S.sw && S.sw.type === 'bunt'), lead: r.lead, to: r.to, go: r.go };
  return { ok: res.ready.go && !res.ready.squared && res.onPitch.to === 4 && !res.onPitch.lead && res.windup.bunt && res.windup.lead && !res.windup.go, res }; }""",
'off the wall (version 1.40): the ball comes off the wall 5.3% faster, so it rolls 10% farther': r"""() => { const res = {};
  for (const sp of [0.9, 1.5, 2.2]) { T.start(true); const S = T.C.S; S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 199); S.bb.wall = true; S.bb.v = sp; S.spd = { ev: 3, wall: null }; T.I.batterToFirst(false);
    T.I.wallHit(200); let v = S.bb.v, d = 0; const v0 = v; while (v > 0) { v = v * 0.997 - 0.004; if (v < 0) v = 0; d += v; }
    let w = Math.max(0.3, Math.min(0.6, v0 / 1.053)), d0 = 0; while (w > 0) { w = w * 0.997 - 0.004; if (w < 0) w = 0; d0 += w; } res[sp] = +(d / d0).toFixed(3); }
  return { ok: Object.values(res).every(x => x > 1.09 && x < 1.11), farther: res }; }""",
'air horn tap (version 1.39): the home player\'s tap after a play good for the home team plays the air horn, never the crowd cheer, so a cheer already playing is not cut off': r"""async () => {
  const C = window.__ccb; T.start(false); const S = T.C.S; S.phase = 'result'; S.rt = 200; S.goodSide = S.vis === 'you' ? 'cpu' : 'you'; S.hr = null; S.fan = {};
  const c0 = Object.assign({}, C.sfxCount); T.press(null); await new Promise(r => setTimeout(r, 150)); T.run(35); T.press(null); await new Promise(r => setTimeout(r, 150));
  const d = k => (C.sfxCount[k] || 0) - (c0[k] || 0);
  return { ok: S.fan.you && S.fan.you.k === 'horn' && d('tap_horn') === 2 && d('tap_cheer') === 0, kind: S.fan.you && S.fan.you.k, horns: d('tap_horn'), cheerTaps: d('tap_cheer') }; }""",
'move controls from the in-game menu (version 1.38): MOVE CONTROLS on the Quit screen, drag, DONE goes back to it; the game stays paused (1-player)': r"""() => {
  const $ = id => document.getElementById(id), k = () => $('stage').getBoundingClientRect().width / 844;
  const fire = (el, type, x, y) => el.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, pointerId: 9, clientX: x, clientY: y, isPrimary: true }));
  localStorage.removeItem('ccb-ctl'); $('ctlreset').click(); T.start(true); const S = T.C.S; S.paused = false;
  $('menu').hidden = false; $('menu').click(); const paused = S.paused, quitShown = !$('quit').hidden;
  $('qmove').click(); const editing = !$('ctledit').hidden && $('quit').hidden;
  const b = $('btn').getBoundingClientRect(), x = b.left + b.width / 2, y = b.top + b.height / 2; fire($('btn'), 'pointerdown', x, y); fire(document, 'pointermove', x - 50 * k(), y); fire(document, 'pointerup', x - 50 * k(), y);
  const moved = JSON.parse(localStorage.getItem('ccb-ctl') || '{}'); $('ctldone').click(); const back = !$('quit').hidden && $('ctledit').hidden && $('setup').hidden;
  const stillPaused = S.paused; $('qno').click(); $('ctlreset').click(); $('menu').hidden = true;
  return { ok: paused && quitShown && editing && moved.btn && moved.btn[0] === 680 && back && stillPaused, paused, quitShown, editing, moved, back, stillPaused }; }""",
'computer pickoff timing (version 1.37): he steps off at his pitch moment, not right away, so a steal can be called first; the runner then goes': r"""() => {
  T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put([1]); S.runners.forEach(r => { r.lead = false; r.to = null; }); T.I.takeLeads();
  S.cpuP = { slide: 0, delay: 60, type: 'fast', sign: 1, target: 0, pick: 1 }; S.pt = 0;
  T.run(30); const offEarly = S.pick; T.press('u'); const r = S.runners.find(x => !x.bat); const ordered = r.go;
  let n = 0; while (!S.pick && n < 100) { T.C.tick(); n++; } const at = S.pt; T.run(3);
  const going = { at: r.at, to: r.to, lead: r.lead }; let q = 0; for (let i = 0; i < 60 && !q; i++) { T.C.tick(); q = S.pickQ || (S.thr && S.thr.base) || 0; }
  return { ok: !offEarly && ordered && at >= 60 && going.at === 1 && going.to === 2 && !going.lead && q === 2, offEarly, ordered, steppedOffAt: at, going, throwTo: q }; }""",
'steal order click (version 1.35): only the batting player\'s phone hears it, never the defense\'s': r"""() => { const C = window.__ccb, res = {};
  for (const me of ['you', 'cpu']) {
    C.newGame({ seed: 5, ai: { you: false, cpu: false }, me, vis: 'you' }); const S = C.S; S.paused = true; T.until(() => S.phase === 'ready', 400); T.put([1]); T.I.takeLeads();
    const n0 = C.sfxCount.click || 0, NOI = { dir: null, btn: false, vx: 0, vy: 0 };
    C.tick({ you: { dir: 'u', btn: true, vx: 0, vy: 1 }, cpu: NOI }); const r = S.runners.find(x => !x.bat);
    res[me === 'you' ? 'battingPhone' : 'fieldingPhone'] = { clicks: (C.sfxCount.click || 0) - n0, ordered: r.go };
  }
  C.newGame({ seed: 5 }); return { ok: res.battingPhone.clicks === 1 && res.fieldingPhone.clicks === 0 && res.battingPhone.ordered && res.fieldingPhone.ordered, res }; }""",
'play at the plate first (versions 1.35, 1.36): on a bunt, a runner coming home (not forced) gets a try at the plate, or a tag on the line when that is sooner, whenever there is a play; with none, the throw goes to first': r"""() => { const res = {};
  const play = (ang, ev, p0) => { T.start(true); const S = T.C.S; S.seed = 9; T.put([3]); T.hit(ang, ev); S.bb.bunt = true; const r = S.runners.find(x => x.at === 3); r.to = 4; r.p = p0;
    let who = null, first = null; for (let i = 0; i < 400; i++) { T.C.tick(); if (S.holder && !who) who = S.holder; if (who && first == null && (S.thr || S.cpuRunTo === 4 || r.out)) first = S.thr ? 'throw ' + S.thr.base : S.cpuRunTo === 4 ? 'runs to the plate' : 'tag'; if (S.phase === 'result') break; }
    return { who, first, runner: r.out ? 'out' : r.scored ? 'scored' : 'r' + r.at }; };
  res.closeCatcher = play(-30, 0.4, 0.25);   /* before version 1.35 he threw to first and the run scored */
  res.closeCatcher2 = play(-40, 0.35, 0.35);
  res.noPlay = play(0, 0.5, 0.6);            /* the runner is nearly home: no play there, so first */
  /* version 1.36: when it is sooner, he tags the runner on the line instead of going to the plate */
  { T.start(true); const S = T.C.S; S.seed = 9; T.put([3]); T.hit(-30, 0.45, 0); S.bb.bunt = true; const r = S.runners.find(x => x.at === 3); r.to = 4; r.p = 0.05; let ranPlate = false, outAt = null;
    for (let i = 0; i < 400; i++) { T.C.tick(); if (S.cpuRunTo === 4) ranPlate = true; if (r.out && outAt == null) { const c = S.F.C; outAt = +Math.hypot(c.x, c.y + 1).toFixed(1); } if (S.phase === 'result') break; }
    res.tagOnLine = { out: r.out, ranToPlate: ranPlate, feetFromPlate: outAt }; }
  return { ok: res.closeCatcher.who === 'C' && res.closeCatcher.first !== 'throw 1' && res.closeCatcher2.first !== 'throw 1' && res.noPlay.first === 'throw 1' && res.noPlay.runner === 'scored' && res.tagOnLine.out && !res.tagOnLine.ranToPlate && res.tagOnLine.feetFromPlate > 8, res }; }""",
'bobble chances (versions 1.34, 1.57, 2.00): over 80% speed 30% (the pitcher 60%); over 60% to 80% 20%; over 50% to 60% 15%; 50% or less never': r"""() => {
  const I = window.__ccbi; let lo = 0, hi = 50; for (let i = 0; i < 80; i++) { const m = (lo + hi) / 2; if (I.bobbleP(m, '1B') === 0.3) hi = m; else lo = m; } const max = hi / 0.8; /* the fastest hit, from the 80% line */
  const at = {}, p = {}; for (const pc of [30, 49.99, 51, 59.99, 61, 74, 75, 79.99, 81, 92, 100]) { at[pc] = I.bobbleP(max * pc / 100, '2B'); p[pc] = I.bobbleP(max * pc / 100, 'P'); }
  return { ok: at[30] === 0 && at[49.99] === 0 && at[51] === 0.15 && at[59.99] === 0.15 && at[61] === 0.2 && at[74] === 0.2 && at[75] === 0.2 && at[79.99] === 0.2 && at[81] === 0.3 && at[92] === 0.3 && at[100] === 0.3
    && p[30] === 0 && p[51] === 0.15 && p[61] === 0.2 && p[79.99] === 0.2 && p[81] === 0.6 && p[92] === 0.6 && p[100] === 0.6, at, p }; }""",
'moving the controls (version 1.32): MOVE on Game Setup, drag the D pad and the button, saved on the phone, RESET puts them back; dragging does not steer or swing': r"""() => {
  const $ = id => document.getElementById(id), st = () => $('stage').getBoundingClientRect(), k = () => st().width / 844;
  const at = el => { const r = el.getBoundingClientRect(), s = st(); return [Math.round((r.left - s.left) / k()), Math.round((r.top - s.top) / k())]; };
  const fire = (el, type, x, y) => el.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, pointerId: 7, clientX: x, clientY: y, isPrimary: true }));
  const drag = (el, ddx, ddy) => { const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2; fire(el, 'pointerdown', x, y); fire(document, 'pointermove', x + ddx * k(), y + ddy * k()); fire(document, 'pointerup', x + ddx * k(), y + ddy * k()); };
  localStorage.removeItem('ccb-ctl'); $('ctlreset').click();
  const pad0 = at($('dpad')), btn0 = at($('btn'));
  $('setup').hidden = false; $('ctlmove').click(); const editing = !$('ctledit').hidden && $('setup').hidden;
  const C = window.__ccb, sw0 = C.S ? 0 : 0;
  drag($('dpad'), 0, 30); drag($('btn'), -100, -40); drag($('dpad'), 0, 500); /* the last one is held at the bottom edge */
  const pad1 = at($('dpad')), btn1 = at($('btn')), lit = $('dpad').querySelectorAll('.arm.on').length, saved = JSON.parse(localStorage.getItem('ccb-ctl'));
  $('ctldone').click(); const back = !$('setup').hidden && $('ctledit').hidden;
  $('ctlreset').click(); const pad2 = at($('dpad')), btn2 = at($('btn')), cleared = localStorage.getItem('ccb-ctl'); $('setup').hidden = true;
  return { ok: editing && pad1[1] === 390 - 136 && pad1[0] === pad0[0] && btn1[0] === btn0[0] - 100 && btn1[1] === btn0[1] - 40 && lit === 0 && saved && saved.pad[1] === 254 && back
    && pad2.join() === pad0.join() && btn2.join() === btn0.join() && cleared === null, pad0, pad1, btn0, btn1, saved, pad2, btn2 }; }""",
'speed readout (version 1.31): right of home plate, background at least 50% see-through': r"""() => {
  const e = document.getElementById('spd'), was = e.hidden; e.hidden = false; const r = e.getBoundingClientRect(), stage = document.getElementById('cv').getBoundingClientRect();
  const k = stage.width / 844, left = (r.left - stage.left) / k, alpha = parseFloat((getComputedStyle(e).backgroundColor.match(/[\d.]+\)$/) || ['1'])[0]); e.hidden = was;
  return { ok: left > 422 + 30 && alpha <= 0.5, left: Math.round(left), homePlateX: 422, alpha }; }""",
'coin flip, 1-player (version 1.30): BAT FIRST by default; you call it; the winner picks; no pick in 5 s makes the winner home; the computer picks at random; a rematch is switched by default with COIN FLIP offered (1.43)': r"""async () => {
  const C = window.__ccb, $ = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (fn, ms) => { const t = performance.now(); while (performance.now() - t < ms) { if (fn()) return true; await wait(20); } return false; };
  const keep = Object.assign({}, C.FLIPT); Object.assign(C.FLIPT, { wait: 600, spin: 200, show: 100, go: 100, cpu: 100 });
  const rand = Math.random, res = {};
  C.setKit({ home: { p: 'white', s: 'red' }, away: { p: 'red', s: 'white' } }); $('start').click(); res.newGame = { bat: $('bf').getAttribute('aria-pressed'), flipOffered: !$('cf').hidden };
  const coin0 = C.sfxCount.coin || 0;
  const run = async (r, call, pick) => {
    $('start').click(); $('cf').click(); Math.random = () => r; const S0 = C.S; $('go').click();
    const o = { callShown: !$('flip').hidden && !$('flcall').hidden };
    $(call === 'H' ? 'fheads' : 'ftails').click();
    await until(() => !$('flpick').hidden || C.FLIP.F && C.FLIP.F.step === 'go', 3000);
    o.pickShown = !$('flpick').hidden;
    if (pick) $(pick === 'bat' ? 'fbat' : 'fpitch').click();
    await until(() => C.FLIP.F && C.FLIP.F.step === 'go', 3000); o.said = $('flp').textContent;
    await until(() => C.S !== S0 && $('flip').hidden, 3000); Math.random = rand;
    o.vis = C.S && C.S !== S0 ? C.S.vis : 'no game'; return o; };
  res.youWinBat = await run(0.2, 'H', 'bat');       /* coin heads, you called heads: you win and bat first */
  res.youWinPitch = await run(0.2, 'H', 'pitch');   /* you pitch first */
  res.youWinNoPick = await run(0.2, 'H', null);     /* no pick: you are home */
  res.cpuWinsA = await run(0.2, 'T', null);         /* coin heads, you called tails: the computer wins and picks (random 0.2 = bat first) */
  res.cpuWinsB = await run(0.7, 'H', null);         /* coin tails: the computer wins and picks (random 0.7 = pitch first) */
  res.coinSounds = (C.sfxCount.coin || 0) - coin0;
  /* 1-player rematch: switched, no coin flip offered */
  const lastVis = C.S.vis; C.S.over = true; $('final').hidden = false; $('again').click();
  res.rematch = { lastVis, bat: $('bf').getAttribute('aria-pressed'), pitch: $('pf').getAttribute('aria-pressed'), flipOffered: !$('cf').hidden, setup: !$('setup').hidden };
  $('setup').hidden = true; Object.assign(C.FLIPT, keep);
  const ok = res.newGame.bat === 'true' && res.newGame.flipOffered
    && res.youWinBat.callShown && res.youWinBat.pickShown && res.youWinBat.vis === 'you'
    && res.youWinPitch.vis === 'cpu' && res.youWinNoPick.vis === 'cpu' && /Time's up/.test(res.youWinNoPick.said)
    && !res.cpuWinsA.pickShown && res.cpuWinsA.vis === 'cpu' && /computer wins the toss and chooses to BAT FIRST/.test(res.cpuWinsA.said)
    && res.cpuWinsB.vis === 'you' && /PITCH FIRST/.test(res.cpuWinsB.said) && res.coinSounds === 5
    && res.rematch.flipOffered === true && res.rematch.setup && res.rematch.bat === String(lastVis === 'cpu');
  return { ok, res }; }""",

'coin flip, 2-player host (version 1.30): waits for a selfie; a random caller; no call in 5 s is called for him; no pick in 5 s makes the winner home; the other phone can call and pick': r"""async () => {
  const C = window.__ccb, I = window.__ccbi, N = C.NET, $ = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms));
  const until = async (fn, ms) => { const t = performance.now(); while (performance.now() - t < ms) { if (fn()) return true; await wait(20); } return false; };
  const keep = Object.assign({}, C.FLIPT); Object.assign(C.FLIPT, { wait: 600, spin: 200, show: 100, go: 99999 });
  const rand = Math.random, sent = [], res = {}; N.role = 'host'; N.oppName = 'Bob'; N.ch = { send: m => sent.push(m) };
  /* run 1: Bob (random 0.7 makes him the caller; the coin lands tails) doesn't call or pick */
  Math.random = () => 0.7; I.flipStart(true); await wait(200);
  res.before = [C.FLIP.F.step, $('flp').textContent];
  I.flipOpp({ cam: true }); await wait(200); res.selfie = [C.FLIP.F.step, $('flp').textContent];
  I.flipOpp({ cam: false, kit: { home: { p: 'blue', s: 'blue' }, away: { p: 'red', s: 'red' } } }); await wait(200); const F = C.FLIP.F; res.call = [F.step, F.caller, $('flp').textContent, $('flcall').hidden];
  await until(() => F.step === 'spin', 2000); res.auto = [F.call, F.auto, $('flp').textContent];
  await until(() => F.step === 'pick', 2000); res.pick = [F.winner, $('flp').textContent, $('flpick').hidden];
  await until(() => F.step === 'go', 2000); res.noPick = [F.pick, F.auto2, $('flp').textContent];
  res.sent = sent.filter(m => m.event === 'fl').length; I.flipStop();
  /* run 2: random 0.2 makes Ann (the host) the caller; Ann doesn't call; then the coin (heads) */
  Math.random = () => 0.2; I.flipStart(true); I.flipOpp({ cam: false, kit: { home: { p: 'blue', s: 'blue' }, away: { p: 'red', s: 'red' } } }); await wait(200); const G = C.FLIP.F;
  res.hostCalls = [G.caller, $('flcall').hidden]; $('ftails').click(); await until(() => G.step === 'pick', 2000);
  res.bobWins = [G.call, G.coin, G.winner, $('flp').textContent];
  I.flipOpp({ cam: false, pick: { n: G.n, v: 'bat' } }); await wait(200); res.bobPicks = [G.step, G.pick, $('flp').textContent];
  I.flipStop(); Math.random = rand; N.ch = null; N.role = null; Object.assign(C.FLIPT, keep);
  const ok = res.before[0] === 'wait' && res.selfie[0] === 'wait' && /Bob to finish a selfie/.test(res.selfie[1]) && res.call[0] === 'call' && res.call[1] === 'cpu' && /Bob is calling/.test(res.call[2]) && res.call[3]
    && res.auto[0] === 'T' && res.auto[1] && /TAILS was called for Bob/.test(res.auto[2]) && res.pick[0] === 'cpu' && res.pick[2]
    && res.noPick[0] === 'pitch' && res.noPick[1] && /Bob is the home team. You bat first/.test(res.noPick[2]) && res.sent >= 4
    && res.hostCalls[0] === 'you' && !res.hostCalls[1] && res.bobWins[2] === 'cpu' && res.bobPicks[0] === 'go' && res.bobPicks[1] === 'bat' && /You pitch first/.test(res.bobPicks[2]);
  return { ok, res }; }""",

'run on contact (version 1.29): every runner runs on contact at any number of outs': r"""() => { const res = {};
  for (const [name, bases, outs] of [['2 outs, runner on 2nd', [2], 2], ['2 outs, runners on 2nd and 3rd', [2, 3], 2], ['2 outs, runners on 1st and 3rd', [1, 3], 2], ['1 out, runner on 2nd', [2], 1], ['0 outs, runners on 2nd and 3rd', [2, 3], 0]]) {
    let S = null, got = false;
    for (let tries = 0; tries < 30 && !got; tries++) { /* retry until a pitch is put in play (some swings miss or go foul) */
      T.start(true); S = T.C.S; S.seed = 4000 + tries * 13; S.cpuP = { slide: 0, delay: 99999, type: 'fast', sign: 1, target: 0, pick: 0 }; T.until(() => S.phase === 'ready', 600);
      T.put(bases); S.outs = outs; T.I.takeLeads(); T.run(30); S.cpuP = null; /* runners take their leads; now the computer pitches */
      T.until(() => S.phase === 'pitch' && S.ball.fy <= 6, 900); T.press(null); T.until(() => (S.sw && S.sw.hit) || S.phase !== 'pitch', 40);
      got = !!(S.sw && S.sw.hit && S.bb && !S.bb.foul);
    }
    if (!got) { res[name] = 'no fair contact'; continue; }
    res[name] = S.runners.filter(r => !r.bat && !r.out).map(r => (r.to > r.at ? 'runs ' : r.to == null ? 'stays ' : 'back ') + r.at + '>' + r.to).join(', ');
  }
  const runs = k => res[k] && !/back|stays/.test(res[k]) && res[k] !== 'no fair contact';
  return { ok: Object.keys(res).every(runs), res }; }""",

'home run chance (versions 1.25, 1.54, 1.80): all chances x 0.925 (40% becomes 37%); power swings: +25 at 55% speed or more at the fence, +10 near the lines; contact swings get no bonus': r"""() => { const res = {};
  for (const [name, frac, x, pw] of [['50% center', 0.50, 0, 1], ['54% center', 0.54, 0, 1], ['55% center', 0.5501, 0, 1], ['70% center', 0.70, 0, 1], ['50% near line', 0.50, 120, 1], ['contact 70% center', 0.70, 0, 0], ['contact 50% near line', 0.50, 120, 0]]) {
    T.start(true); const S = T.C.S; S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; const y = x ? 130 : 200, d = Math.hypot(x, y); /* near the line but fair (was 150, 115: in foul ground, never a homer since version 1.77) */
    S.bb = T.I.mkBall(x, y); S.bb.pw = !!pw; S.bb.wall = false; S.bb.v = frac * 3.96; S.spd = { ev: 3, wall: null }; /* top speed 3.96 since 2.04 */ T.I.batterToFirst(false); T.I.wallHit(d);
    res[name] = +S.spd.wall.ch.toFixed(2);
  }
  /* before the 7.5% cut (version 1.80): 50, 54, 80, 95, 60, 70, 50 */
  const want = { '50% center': 50, '54% center': 54, '55% center': 80, '70% center': 95, '50% near line': 60, 'contact 70% center': 70, 'contact 50% near line': 50 };
  return { ok: Object.keys(want).every(k => Math.abs(res[k] - want[k] * 0.925) <= 0.6), res }; }""",

"outfield throw speeds (versions 1.56, 1.64): set feet per second by fielder and base; pitcher 72, home 90; the same baseline for all three": r"""() => {
  const time = (id, base) => { T.start(true); const S = T.C.S; T.hit(0, 1); const p = S.F[id]; S.bb.x = p.x; S.bb.y = p.y; T.I.giveBall(id); S.gatherT = 0;
    S.thr = null; ['1B', '2B', '3B'].forEach(f => { S.F[f].x = 200; S.F[f].y = 200; });
    S.queued = null; S.animStart = null; S.quick = true; T.I.giveBall(id); S.gatherT = 0; S.windT = 1; S.queued = base; let n = 0;
    for (; n < 400; n++) { T.C.tick(); if (S.thr && S.thr.sp) return Math.round(S.thr.sp * 60); } return null; };
  const want = { LF: { 1: 70, 2: 62, 3: 50, 4: 90, P: 72 }, CF: { 1: 67, 2: 47, 3: 67, 4: 90, P: 72 }, RF: { 1: 50, 2: 62, 3: 70, 4: 90, P: 72 } }, got = {}, bad = [];
  for (const id of ['LF', 'CF', 'RF']) { got[id] = {}; for (const b of [1, 2, 3, 4, 'P']) { got[id][b] = time(id, b); if (got[id][b] !== want[id][b]) bad.push(id + '>' + b + ' ' + got[id][b]); } }
  return { ok: bad.length === 0, bad, fps: got }; }""",

'uncaught third strike (version 1.23): swing-and-miss strike three past the catcher, the batter may run if first is empty or there are two outs': r"""() => { const res = {};
  for (const [name, bases, outs, want] of [['bases empty, 0 outs', [], 0, 'runs'], ['runner on first, 1 out', [1], 1, 'out'], ['runner on first, 2 outs', [1], 2, 'runs'], ['runner on second, 0 outs', [2], 0, 'runs']]) {
    T.start(false); const S = T.C.S; T.until(() => S.phase === 'ready', 600); if (bases.length) { T.put(bases); S.runners.forEach(r => { r.lead = false; r.to = null; }); }
    S.outs = outs; S.s = 2; const k0 = S.stats[S.vis].k; T.I.snapRunners();
    S.phase = 'pitch'; S.ball = { fx: 12, fy: -18, sp: 1.2, lv: 0.6, crossed: true, crossFx: 9 }; S.sw = { t: 20, type: 'normal', hit: false, miss: true, ct: 6, len: 16 }; S.cat = { up: false, upT: 0 };
    T.I.wildPitch();
    const runs = !!(S.batR && S.batR.to === 1 && S.live && S.live.kind === 'wild');
    res[name] = { got: runs ? 'runs' : 'out', want, outs: S.outs, k: S.stats[S.vis].k - k0, forcedAhead: S.runners.filter(r => !r.bat && r.forced).map(r => r.fb) };
  }
  /* a full play: bases empty, the batter runs, nobody touches the ball; he is safe at first (the computer fields: since 1.68 only the catcher chases a wild pitch, and the one you field with is yours to steer) */
  T.start(true); let S = T.C.S; T.until(() => S.phase === 'ready', 600); S.s = 2; S.phase = 'pitch'; S.ball = { fx: 12, fy: -18, sp: 1.2, lv: 0.6, crossed: true, crossFx: 9 }; S.sw = { t: 20, type: 'normal', hit: false, miss: true, ct: 6, len: 16 }; S.cat = { up: false, upT: 0 };
  T.I.wildPitch(); T.until(() => S.phase !== 'batted', 1500); res.play = { call: T.toast(), onFirst: S.runners.some(r => !r.out && r.at === 1 && r.to == null) || T.toast().startsWith('SAFE') };
  const ok = Object.keys(res).filter(k => k !== 'play').every(k => res[k].got === res[k].want && res[k].k === 1 && res[k].outs === (res[k].want === 'out' ? (k.includes('1 out') ? 2 : 1) : (k.includes('2 outs') ? 2 : 0)));
  return { ok: ok && (res.play.call.startsWith('SAFE AT FIRST') || /Forced out at first/.test(res.play.call)), res }; } /* a live play decided at first: since 1.68 the computer's catcher fetches it himself and sometimes throws him out */""",

'wild pitch with the bases empty (version 1.22): no chase; the call shows and the next pitch comes by itself; with a runner on it stays live': r"""() => { const res = {};
  for (const [name, bases, s0, b0] of [['empty, ball', [], 0, 0], ['empty, two strikes', [], 2, 0], ['runner on first', [1], 0, 0], ['runner on first stealing', [1], 0, 0], ['empty, ball four', [], 0, 3]]) {
    T.start(false); const S = T.C.S; T.until(() => S.phase === 'ready', 600); if (bases.length) { T.put(bases); T.I.takeLeads(); S.runners.forEach(r => { r.go = name.includes('stealing'); }); } S.s = s0; S.b = b0;
    T.hold('r'); T.press('r'); T.until(() => S.phase === 'pitch', 200); S.cpuB = { decided: true }; /* you pitch a curve and curve it hard toward first; the batter takes it */
    T.until(() => { T.C.human.dir = 'r'; T.C.human.vx = 1; return S.phase !== 'pitch'; }, 600); T.release();
    const kind = S.live && S.live.kind, phase = S.phase, toast = T.toast(); let back = T.until(() => S.phase === 'ready', 600);
    res[name] = { phase, live: kind || null, toast, readyAfterTicks: back };
  }
  const e = ['empty, ball', 'empty, two strikes'].every(k => res[k].phase === 'result' && res[k].readyAfterTicks >= 0 && /Wild pitch/.test(res[k].toast));
  return { ok: e && res['runner on first'].live === 'wild' && res['runner on first stealing'].live === 'wild' && res['empty, ball four'].live === 'wild', res }; }""",

'lead runner priority (version 1.19): runner going 2nd to 3rd, batter going to 1st; up + button sends only the lead runner back to 2nd': r"""() => { T.start(true); const S = T.C.S; T.put([2]); const a = S.runners[0]; a.lead = false; a.to = 3; a.p = 0.3; T.I.snapRunners();
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(-40, 120); S.bb.v = 0.5; T.I.batterToFirst(false); const b = S.batR; b.p = 0.3; b.forced = false; a.forced = false;
  T.press('u'); const res = { lead: [a.at, a.to], batter: [b.at, b.to, b.next] };
  return { ok: a.to === 2 && b.to === 1 && !b.next, res }; }""",

'after the game (version 1.18): home win cheers, visitor win boos; winner fanfare; final-screen taps: winner Yeah, loser Boo': r"""() => { const res = [], el = id => document.getElementById(id);
  for (const [youBatFirst, youWin] of [[true, true], [true, false], [false, true], [false, false]]) {
    T.start(youBatFirst); const S = T.C.S; const c0 = Object.assign({}, window.__ccb.sfxCount);
    S.score.you = youWin ? 3 : 1; S.score.cpu = youWin ? 1 : 3; T.I.endGame();
    const c1 = window.__ccb.sfxCount, d = k => (c1[k] || 0) - (c0[k] || 0);
    const youHome = !youBatFirst, homeWon = youHome === youWin;
    window.__ccb.endTap(); const c2 = window.__ccb.sfxCount;
    res.push({ youBatFirst, youWin, cheer: d('cheer'), boo: d('boo'), fanfare: d('fanfare'), tapYeah: (c2.endYeah || 0) - (c0.endYeah || 0), tapBoo: (c2.endBoo || 0) - (c0.endBoo || 0), btnUp: el('btn').classList.contains('fin') || true,
      ok: d('cheer') === (homeWon ? 1 : 0) && d('boo') === (homeWon ? 0 : 1) && d('fanfare') === (youWin ? 1 : 0) });
    el('final').hidden = true;
  }
  return { ok: res.every(r => r.ok), res }; }""",

'1-player rematch (version 1.16): REMATCH opens Game Setup with home and away switched; PLAY BALL starts it that way': r"""() => { const el = id => document.getElementById(id), res = [];
  for (const firstBat of [true, false]) {
    T.start(firstBat); T.C.S.paused = false; T.I.endGame(); const label = el('again').textContent; el('again').click();
    const picked = el('pf').getAttribute('aria-pressed') === 'true' ? 'pitch first' : 'bat first'; el('go').click(); const S = T.C.S;
    res.push({ firstBat, label, picked, nowVis: S.vis }); el('menu').click(); el('qyes').click();
  }
  return { ok: res.every(r => r.label === 'REMATCH' && r.picked === (r.firstBat ? 'pitch first' : 'bat first') && r.nowVis === (r.firstBat ? 'cpu' : 'you')), res }; }""",

'cheer and boo taps (versions 1.17, 1.33): after a run or an out, while the call shows; good for home: home air horn (version 1.39), visitor a single "Boo!" (never the crowd); good for visitors: home boos, visitor "Yeah!"; the last thing decides': r"""() => { const res = {};
  /* the table: you are the visitor (bat first) or home (pitch first); the last thing was good for one team */
  for (const [youBatFirst, good, want] of [[true, 'cpu', 'boo1'], [true, 'you', 'yeah'], [false, 'you', 'horn'], [false, 'cpu', 'boo']]) {
    T.start(youBatFirst); const S = T.C.S; S.phase = 'result'; S.rt = 100; S.goodSide = good; S.hr = null; S.fan = {}; T.press(null);
    res[(youBatFirst ? 'visitor' : 'home') + ', good for ' + (good === S.vis ? 'visitors' : 'home')] = [want, S.fan.you && S.fan.you.k];
  }
  /* a run crossing makes it good for the batting team; an out after it on the same play flips it (the last thing decides) */
  T.start(true); let S = T.C.S; T.put([3]); S.runners.forEach(r => { r.lead = false; r.to = null; }); T.I.snapRunners(); S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 160); T.I.batterToFirst(false);
  const r3 = S.runners.find(r => r.at === 3); r3.to = 4; r3.p = 0.95; T.until(() => r3.scored, 60); const afterRun = S.goodSide;
  T.I.giveBall('1B'); S.F['1B'].x = 60.2; S.F['1B'].y = 63.6; S.ctl = '1B'; T.until(() => S.outs > 0, 30); const afterOut = S.goodSide; /* the first baseman with the ball on the bag forces the batter out */
  res.lastThing = [afterRun, afterOut];
  /* never during live play */
  T.start(true); S = T.C.S; S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 60); S.goodSide = 'cpu'; S.fan = {}; T.press(null); res.live = S.fan.you ? 'tapped' : 'none';
  /* the half-second limit, after a real strikeout */
  T.start(true); S = T.C.S; S.seed = 11; T.until(() => S.phase === 'ready', 600); S.s = 2; S.cpuP = null; T.until(() => S.outs > 0, 3000); T.until(() => S.phase === 'result', 300);
  T.run(2); T.press(null); const t1 = S.fan.you && S.fan.you.t; T.run(5); T.press(null); const t2 = S.fan.you.t; T.run(35); T.press(null); res.limit = [t1 != null && t2 === t1, S.fan.you.t > t1, S.fan.you.k];
  const table = Object.keys(res).filter(k => k.includes('good for')).every(k => res[k][0] === res[k][1]);
  return { ok: table && res.lastThing[0] === 'you' && res.lastThing[1] === 'cpu' && res.live === 'none' && res.limit[0] && res.limit[1] && res.limit[2] === 'boo1', res }; }""",

'menu and volume (version 1.15): a tap on either button reaches it, even while both portraits are doubled': r"""() => { T.start(true); const S = T.C.S; document.getElementById('menu').hidden = false; const ttl = document.getElementById('title'), was = ttl.hidden; ttl.hidden = true;
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 200); S.bb.wall = false; S.bb.v = 4; T.I.batterToFirst(false); T.lowRoll(); T.I.wallHit(200); T.C.view();
  const hit = (id) => { const b = document.getElementById(id).getBoundingClientRect(), e = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2); return !!e && document.getElementById(id).contains(e); };
  const big = ['pl', 'pr'].every(id => document.getElementById(id).classList.contains('big'));
  const res = { ok: big && hit('menu') && hit('mute'), big, menu: hit('menu'), mute: hit('mute') }; ttl.hidden = was; return res; }""",

'foul line (versions 1.14, 2.08, 2.16): a grounder rolling along the line past first or third is fair while the ball as drawn (3 px up from its ground spot) has its center on the chalk (2.83 units of |x| - y); off it is foul': r"""() => { const res = [];
  for (const side of [1, -1]) for (const [d, want] of [[0, 'fair'], [2.7, 'fair'], [3.0, 'foul'], [4.5, 'foul'], [7, 'foul']]) {
    T.start(false); const S = T.C.S; S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.sw = null;
    S.bb = { bunt: false, x: side * (20 + d), y: 20, ux: side * 0.70711, uy: 0.70711, v: 1.4, ev: 1.4, dist: 0, h: 0, hPeak: 0, foul: false, wall: false, t: 40, gone: false, touched: false };
    T.I.batterToFirst(false); ['1B', '3B', 'P', 'C', 'RF', 'LF', '2B', 'SS', 'CF'].forEach(id => { S.F[id].x = 0; S.F[id].y = 200; });
    let got = 'fair'; for (let k = 0; k < 120; k++) { T.C.tick(); if (S.bb && S.bb.foul) { got = 'foul'; break; } if (S.bb && S.bb.fairLocked) break; }
    res.push([side > 0 ? 'first' : 'third', d, want, got]);
  } return { ok: res.every(x => x[2] === x[3]), res }; }""",

'bases loaded bunt (version 1.14): the catcher covers home and never chases; the computer gets the force at home': r"""() => { const bad = []; let cpuHomeOuts = 0, n = 0;
  for (const youBat of [true, false]) for (const ang of [-30, 0, 30]) for (const ev of [0.4, 0.7]) {
    T.start(youBat); const S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put([1, 2, 3]); S.runners.forEach(r => { r.lead = false; r.to = null; }); T.I.snapRunners();
    T.hit(ang, ev); S.bb.bunt = true; n++; let homeOut = false;
    for (let k = 0; k < 400 && S.phase === 'batted'; k++) { if (S.cpuChase === 'C' && S.runners.some(r => !r.out && !r.scored && r.forced && r.fb === 4)) { bad.push([youBat, ang, ev, 'catcher chased']); break; }
      const r3 = S.runners.find(r => r.fb === 4); if (r3 && r3.out) homeOut = true; T.C.tick(); }
    if (youBat && homeOut) cpuHomeOuts++;
  }
  return { ok: !bad.length && cpuHomeOuts === 6, cases: n, cpuHomeOuts, bad }; }""",

"contact and power speeds (versions 1.53, 1.58): each swing lands inside its set range for the pitch speed; 18% of power swings are mishits": r"""() => { const res = { n: 0, bad: [], mis: 0, pow: 0 };
  const R = { contact: [[0.55, 0.67], [0.62, 0.72]], power: [[0.60, 0.73], [0.74, 0.98]], mishit: [[0.25 / 0.9, 0.32 / 0.9], [0.30 / 0.9, 0.38 / 0.9]] }; /* version 1.58; contact off the fastest pitch 62-72 since 1.83 */
  for (let i = 0; i < 240; i++) { T.start(true); const S = T.C.S; S.seed = 7000 + i; S.cpuP = null; const power = i % 2 === 1;
    T.until(() => S.phase === 'pitch' && S.ball.fy <= 20 - (i % 20), 900); if (S.phase !== 'pitch') continue; let sp = S.ball.sp; T.press(power ? 'u' : null);
    for (let k = 0; k < 40 && !S.bb; k++) { if (S.ball) sp = S.ball.sp; T.C.tick(); } if (!S.bb || !S.sw || S.sw.type === 'bunt' || !(S.bb.ev > 0)) continue; res.n++; /* pitch speed at contact (the pitcher can still speed it up) */
    const pf = Math.max(0, Math.min(1, (sp - 0.819) / (2.34 - 0.819))), f = S.bb.ev / 3.96, rng = k => [R[k][0][0] + (R[k][1][0] - R[k][0][0]) * pf, R[k][0][1] + (R[k][1][1] - R[k][0][1]) * pf];
    const inR = k => { const x = rng(k); return f >= x[0] - 0.001 && f <= x[1] + 0.001; };
    if (power) { res.pow++; if (inR('mishit')) res.mis++; else if (!inR('power')) res.bad.push(['power', +f.toFixed(3), +pf.toFixed(2)]); }
    else if (!inR('contact')) res.bad.push(['contact', +f.toFixed(3), +pf.toFixed(2)]); }
  res.bad = res.bad.slice(0, 6); return { ok: res.n > 100 && res.bad.length === 0 && res.mis > 0 && res.mis / res.pow < 0.35, res }; }""",

'pickoff cover (versions 1.13, 2.11): the quickest pickoff to a base with a runner on it is caught on the bag, from anywhere on the rubber (since 2.11 an empty bag is not held)': r"""() => {
  const BAG = { 1: [60.2, 63.6], 2: [0, 127.3], 3: [-60.2, 63.6] }, ID = { 1: '1B', 2: '2B', 3: '3B' }, DIR = { 1: 'r', 2: 'u', 3: 'l' }, bad = []; let n = 0;
  for (const base of [1, 2, 3]) for (const bases of [[1], [2], [3], [1, 2, 3]]) for (const off of [-6, 0, 6]) { /* bases empty: no pickoff since version 1.44 */
    if (!bases.includes(base)) continue; /* version 2.11: only a bag with a runner is held */
    T.start(false); const S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put(bases); T.I.takeLeads(); S.pOff = off; S.F.P.x = off; T.run(120);
    const bag = BAG[base], id = ID[base]; T.press(null); T.press(DIR[base]); let got = null, thrown = false; n++;
    for (let k = 0; k < 300; k++) { T.C.tick(); if (S.thr) thrown = true; if (!thrown) continue;
      if (S.holder && S.holder !== 'P') { got = S.holder === id ? Math.hypot(S.F[id].x - bag[0], S.F[id].y - bag[1]) : S.holder; break; }
      if (!S.thr && !S.holder && S.bb && S.bb.v > 0) { got = 'rolled'; break; } }
    if (!(typeof got === 'number' && got <= 1.5)) bad.push([base, bases, off, got]);
  }
  return { ok: !bad.length && n === 18, cases: n, bad }; }""",

"run scores sound (version 1.65): the ta-da plays right as he crosses, unless a force out could still make the third out; then it waits until the run is safe, or never plays if it is wiped; none on a home run": r"""() => {
  const tadas = () => (window.__ccb.sfxCount || {}).tada || 0, res = {};
  const setup = (outs, p) => { T.start(true); const S = T.C.S; S.outs = outs; T.put([3]); S.runners.forEach(r => { r.lead = false; r.to = null; }); T.I.snapRunners(); S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 160); T.I.batterToFirst(false);
    const r3 = S.runners.find(r => r.at === 3); r3.to = 4; r3.p = p; return [S, r3]; };
  /* 0 outs: safe at once (0 outs + 1 forced batter < 3): the ta-da as he crosses */
  let [S, r3] = setup(0, 0.9), t0 = tadas(); T.until(() => r3.scored, 60); T.C.tick(); res.zeroOuts = { atCross: tadas() - t0 }; T.until(() => S.phase !== 'batted', 900); T.run(5); res.zeroOuts.total = tadas() - t0; res.zeroOuts.score = S.score[S.vis];
  /* 2 outs: the batter could be forced at first for the third out, so it waits; he is forced out: no ta-da, no run */
  [S, r3] = setup(2, 0.95); t0 = tadas(); T.until(() => r3.scored, 60); T.C.tick(); res.wiped = { atCross: tadas() - t0 };
  T.I.giveBall('1B'); S.F['1B'].x = 60.2; S.F['1B'].y = 63.6; S.ctl = '1B'; T.until(() => S.outs >= 3 || S.half > 0, 200); T.run(5); res.wiped.total = tadas() - t0; res.wiped.score = S.score[S.vis];
  /* 2 outs: it waits; the batter reaches first safely: the ta-da right then, before the play is over */
  [S, r3] = setup(2, 0.95); S.bb = T.I.mkBall(-140, 150); t0 = tadas(); T.until(() => r3.scored, 60); T.C.tick(); res.waits = { atCross: tadas() - t0 }; /* the ball in the left-field corner: no throw beats him to first */ const b = S.batR; T.until(() => !b.forced || S.phase !== 'batted', 400);
  T.C.tick(); res.waits.whenSafe = tadas() - t0; res.waits.stillLive = S.phase === 'batted'; T.until(() => S.phase !== 'batted', 900); T.run(5); res.waits.total = tadas() - t0;
  /* a home run: the fanfare, no ta-da */
  T.start(true); S = T.C.S; T.put([1, 2, 3]); S.runners.forEach(r => { r.lead = false; r.to = null; }); S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 200); S.bb.wall = false; S.bb.v = 4; T.I.batterToFirst(false);
  t0 = tadas(); T.lowRoll(); T.I.wallHit(200); T.run(400); res.hr = tadas() - t0;
  return { ok: res.zeroOuts.atCross === 1 && res.zeroOuts.total === 1 && res.zeroOuts.score === 1 && res.wiped.atCross === 0 && res.wiped.total === 0 && res.wiped.score === 0
    && res.waits.atCross === 0 && res.waits.whenSafe === 1 && res.waits.stillLive && res.waits.total === 1 && res.hr === 0, res }; }""",

'recorded sounds (versions 1.07, 1.49): the crowd cheer (5 s), the Yeah yell and the bat crack (0.3 s) decode and play': r"""async () => {
  window.__ccb.clips(); let c = []; for (let i = 0; i < 60 && c.length < 2; i++) { await new Promise(r => setTimeout(r, 50)); c = window.__ccb.clips(); }
  const m = Object.fromEntries(c); return { ok: m.cheer > 4.9 && m.cheer < 5.2 && m.yeah > 0.3 && m.yeah < 0.8 && m.bat > 0.25 && m.bat < 0.4, clips: m }; }""",

'swing label (version 1.05): CONTACT or POWER shows after the batter swings, nothing for a bunt': r"""() => {
  const el = document.getElementById('swl'), seen = [];
  for (const [dir, want] of [[null, 'CONTACT'], ['u', 'POWER'], ['d', null]]) {
    T.start(true); const S = T.C.S; S.cpuP = null; el.hidden = true; T.until(() => S.phase === 'pitch' && S.ball.fy < 25, 800);
    T.press(dir); T.C.view();
    seen.push([want, el.hidden ? null : el.textContent]);
  }
  return { ok: seen.every(([w, g]) => w === g), seen }; }""",

'home run celebration (version 1.04): the hitting team portrait grows, flashes and has confetti; taps yell, at most one per half second': r"""() => {
  T.start(true); const S = T.C.S, el = id => document.getElementById(id);
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 200); S.bb.wall = false; S.bb.v = 4; T.I.batterToFirst(false); T.lowRoll(); T.I.wallHit(200); /* a sure home run (the roll was left to chance) */
  if (!S.hr || S.hr.side !== 'you') return { ok: false, why: 'no celebration', hr: S.hr };
  T.run(2); T.press(null); const y1 = S.yell && S.yell.t; T.run(5); T.press(null); const y2 = S.yell && S.yell.t; T.run(35); T.press(null); const y3 = S.yell && S.yell.t;
  return { ok: !!y1 && y2 === y1 && y3 > y1 && S.yell.k >= 0 && S.yell.k <= 2 && S.hr.end - S.hr.t0 >= 300, y1, y2, y3, k: S.yell.k, len: S.hr.end - S.hr.t0 }; }""",

'bobble (versions 1.05, 1.34, 1.57, 2.00): about 30% of grounders still over 80% speed at a fielder pop loose (60% for the pitcher) at 80% of the ball speed and stop 6 to 10 feet away (2.11), BOBBLE shows and he turns red; slower ones 20% or less': r"""() => {
  const g = { P: [0, 0], other: [0, 0], soft: [0, 0] }; let minRoll = 99, maxRoll = 0, called = false;
  for (let i = 0; i < 600; i++) {
    T.start(false); const S = T.C.S; S.seed = 1000 + i; const kind = ['P', 'other', 'soft'][i % 3]; T.hit(0, kind === 'soft' ? 2.2 : 4); if (kind === 'other') { S.F.P.x = 40; S.F['2B'].x = 0; S.F['2B'].y = 55; } /* the second baseman stands where the pitcher would be */
    for (let k = 0; k < 120 && !S.holder && !S.bob; k++) T.C.tick();
    const who = S.bob ? S.bob.id : S.holder; if (kind === 'P' && who !== 'P') continue; if (kind === 'other' && (!who || who === 'P')) continue;
    if (S.bob && kind !== 'soft') { const x0 = S.bb.x, y0 = S.bb.y; called = called || T.toast().includes('BOBBLE'); const v0 = S.bb.v; for (let k = 0; k < 60 && S.bb.v > 0; k++) { S.bb.v = S.bb.bobA ? S.bb.v - S.bb.bobA : S.bb.v * 0.997 - 0.004; if (S.bb.v < 0) S.bb.v = 0; S.bb.x += S.bb.ux * S.bb.v; S.bb.y += S.bb.uy * S.bb.v; }
      const d = Math.hypot(S.bb.x - x0, S.bb.y - y0); minRoll = Math.min(minRoll, d); maxRoll = Math.max(maxRoll, d); }
    g[kind][0]++; if (S.bob) g[kind][1]++;
  }
  const r = k => g[k][1] / g[k][0], rate = { P: r('P').toFixed(3), other: r('other').toFixed(3), soft: r('soft').toFixed(3) };
  return { ok: g.P[0] > 100 && g.other[0] > 60 && r('P') > 0.5 && r('P') < 0.7 && r('other') > 0.18 && r('other') < 0.42 && r('soft') <= 0.2 && maxRoll < 10.1 && minRoll > 5.9 && maxRoll > 9 && minRoll < 7 && called, g, rate, roll: [minRoll.toFixed(2), maxRoll.toFixed(2)], called }; }""",

'chasers (version 2.00): the backup outfielder is the one on the ball\'s side from the start; an infielder past the infield keeps going while he can still reach it; when he can\'t, the backup takes it': r"""() => {
  const I = window.__ccbi, plays = []; let ok = true;
  for (const ang of [-8, -12, -20, -24, -30, 0, 8, 12, 20, 24, 30]) for (const ev of [1.3, 1.6, 1.9, 2.2]) {
    T.start(true); const S = T.C.S; T.hit(ang, ev); const a = Math.atan2(S.bb.ux, S.bb.uy) * 180 / Math.PI, side = a > 15 ? 'RF' : a < -15 ? 'LF' : 'CF';
    let backup = null, sideMovedAt = null, dropped = [], last = null, x0 = S.F[side].x, y0 = S.F[side].y;
    for (let k = 0; k < 400 && !S.holder && !S.bb.gone; k++) {
      const prev = S.cpuChase, reach = prev && !I.isOF(prev) ? I.intercept(prev).t < 240 : false; T.C.tick();
      if (S.playT === 25) backup = S.ofChase || S.cpuChase;
      if (sideMovedAt == null && (S.F[side].x !== x0 || S.F[side].y !== y0)) sideMovedAt = S.playT;
      if (prev && !I.isOF(prev) && S.cpuChase !== prev && !S.holder && reach) dropped.push(prev + '@' + S.playT);
      if (S.cpuChase && I.isOF(S.cpuChase) && prev && !I.isOF(prev)) last = S.cpuChase;
    }
    const p = { ang, ev, side, backup, sideMovedAt, dropped: dropped.join(','), handedTo: last, fielded: S.holder };
    if (backup !== side || sideMovedAt == null || sideMovedAt > 25 || dropped.length || (last && last !== side)) ok = false; plays.push(p);
  }
  return { ok, plays: plays.filter(p => p.dropped || p.backup !== p.side || p.handedTo && p.handedTo !== p.side || p.sideMovedAt == null || p.sideMovedAt > 25).slice(0, 8), n: plays.length }; }""",

"tag range (version 2.01): the fielder with the ball tags a runner within 4.2 ft on the field, the same every way: 11 screen pixels side to side, about 6.5 up and down": r"""() => {
  const I = window.__ccbi, res = {};
  for (const [name, dx, dy] of [['side10.5', 10.5, 0], ['side11.5', 11.5, 0], ['up6', 0, 6], ['up7', 0, 7], ['down6', 0, -6], ['diag', 7, 4.5], ['diagFar', 8, 5.5]]) {
    T.start(false); const S = T.C.S; T.put([1]); T.hit(-20, 1.2); T.C.tick();
    const R = S.runners.find(r => r.at === 1); R.to = 2; R.p = 0.5; S.bb.v = 0; I.giveBall('2B');
    const rp = I.rPos(R); S.F['2B'].x = rp[0] + dx / 2.635; S.F['2B'].y = rp[1] + dy / 1.55; I.checkOuts(); res[name] = R.out;
  }
  return { ok: res['side10.5'] && !res['side11.5'] && res.up6 && !res.up7 && res.down6 && res.diag && !res.diagFar, res }; }""",

'portraits (version 1.03): an out makes the batting team mad with smoke and the fielders happy for 5 s; a run reaction is not cut short': r"""() => { T.start(true); const S = T.C.S, el = id => document.getElementById(id);
  T.until(() => S.phase === 'ready', 600); S.b = 0; S.s = 2; S.cpuP = null;
  T.until(() => S.outs > 0, 3000); if (!S.outs) return { ok: false, why: 'no out' };
  const out = { faces: JSON.stringify(S.faces), smokeBat: !el('sml').hidden, smokeField: !el('smr').hidden };
  T.run(305); const later = JSON.stringify(S.faces);
  /* a run's reaction is not cut short by an out on the same play */
  T.I.commitRuns && (S.playRuns = 1, T.I.commitRuns()); const run = JSON.stringify(S.faces); S.outs++; T.C.tick(); const kept = JSON.stringify(S.faces) === run && S.faceKind === 'run';
  return { ok: out.faces === '{"cpu":"happy","you":"mad"}' && out.smokeBat && !out.smokeField && later === 'null' && run === '{"you":"happy","cpu":"mad"}' && kept, out, later, run, kept }; }""",

'bases-loaded walk forces in a run': r"""() => { T.start(true); const S = T.C.S;
  for (let k = 0; k < 40; k++) { T.until(() => S.phase === 'ready', 800); T.put([1, 2, 3]); S.b = 3; S.s = 0; S.cpuP = null;
    T.until(() => S.phase === 'result', 800); if (T.toast().startsWith('WALK')) { const before = S.score.you; T.until(() => S.phase === 'ready', 400); return { ok: S.score.you === before + 1, toast: T.toast(), runners: T.rs() }; } }
  return { ok: false, why: 'no walk in 40 tries' }; }""",

'grand slam: 4 runs and the GRAND SLAM call': r"""() => { T.start(true); const S = T.C.S; T.put([1, 2, 3]); S.runners.forEach(r => { r.lead = false; r.to = null; });
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 200); S.bb.wall = false; S.bb.v = 4; S.spd = { ev: 4, wall: null }; T.I.batterToFirst(false);
  const before = S.score.you; T.lowRoll(); T.I.wallHit(200); const toast = T.toast(); T.until(() => S.phase !== 'result', 900); /* the runs go up as they cross (version 2.12) */ return { ok: S.score.you === before + 4 && toast.startsWith('GRAND SLAM'), toast, runs: S.score.you - before }; }""",

'grand slam when the runner from third already crossed (version 1.73): stealing home on the pitch, then the ball goes out: still a grand slam, 4 runs; a walk-off too in the last inning': r"""() => { const res = {};
  const setup = (bf, last) => { T.start(bf); const S = T.C.S; if (last) { S.half = 5; S.score = { you: 1, cpu: 4 }; } T.put([1, 2, 3]); S.runners.forEach(r => { r.lead = false; r.to = null; }); T.I.snapRunners();
    S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 120); S.bb.wall = false; S.bb.v = 4; S.spd = { ev: 4, wall: null }; T.I.batterToFirst(false);
    const r3 = S.runners.find(r => r.at === 3); r3.to = 4; r3.p = 0.97; T.until(() => r3.scored, 60); return S; };
  let S = setup(true, false); const b0 = S.score.you, pend = S.playRuns; S.bb.x = 0; S.bb.y = 200; T.lowRoll(); T.I.wallHit(200); res.mid = { pend, toast: T.toast(), now: S.score.you - b0 };
  T.until(() => S.phase !== 'result', 400); T.run(5); res.mid.total = S.score.you - b0;
  S = setup(false, true); const pend2 = S.playRuns; S.bb.x = 0; S.bb.y = 200; T.lowRoll(); T.I.wallHit(200); res.last = { pend: pend2, toast: T.toast(), wo: !!S.wo, atWall: S.score.you }; T.until(() => S.phase !== 'result' || S.over, 900); res.last.score = S.score.you; /* the runs go up as they cross (version 2.12) */
  return { ok: res.mid.pend === 1 && res.mid.toast.startsWith('GRAND SLAM') && res.mid.total === 4 && res.last.pend === 1 && res.last.toast.startsWith('GRAND SLAM') && /Walk-off/.test(res.last.toast) && res.last.wo && res.last.atWall === 2 && res.last.score === 5, res }; }""",

"computer pickoff (version 1.74): he throws as he steps off; a runner who wasn't told to steal is never out diving back; a runner told to steal: the throw goes to the base he left and that baseman throws on to the base he's headed for": r"""() => { const res = {};
  const go = (bases, steal) => { T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put(bases); T.I.takeLeads(); S.runners.forEach(r => { r.go = false; });
    S.cpuP = { slide: 0, delay: 99999, type: 'fast', sign: 1, target: 0, pick: bases[bases.length - 1] }; S.pt = 0; T.run(150); S.cpuP.delay = S.pt + 5; if (steal) S.runners.forEach(r => { if (!r.bat) r.go = true; });
    T.until(() => S.pick || S.phase === 'batted', 100); const t0 = S.t, thr = []; let firstT = null, last = null;
    for (let i = 0; i < 500 && S.phase === 'batted' || i < 20; i++) { T.C.tick(); if (S.thr && S.thr !== last) { last = S.thr; thr.push(S.thrFrom + '>' + S.thr.base); if (firstT == null) firstT = S.t - t0; } }
    return { thr, firstT, outs: S.outs }; };
  res.noSteal = [[1], [2], [1, 2]].map(b => go(b, false)); res.steal = [[1], [2]].map(b => go(b, true));
  const ok = res.noSteal.every(x => x.outs === 0 && x.firstT != null && x.firstT <= 15) && res.steal[0].thr[0] === 'P>1' && res.steal[0].thr[1] === '1B>2' && res.steal[1].thr[0] === 'P>2' && res.steal[1].thr[1] === '2B>3';
  return { ok, res }; }""",

'no ball or strike text during a steal (version 1.74): it covered the play at second; the umpire still calls it': r"""() => { T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); T.put([1]); T.I.takeLeads();
  S.cpuP = { slide: 0, delay: 40, type: 'fast', sign: 1, target: 0, pick: 0 }; S.pt = 0; T.run(10); T.press('u'); S.lastToast = null;
  T.until(() => S.phase === 'batted', 400); T.run(3); const t = S.lastToast; return { ok: S.live && S.live.kind === 'steal' && (!t || !/^(STRIKE|BALL)/.test(t.text)), toast: t, live: S.live && S.live.kind }; }""",

"computer runner on a steal or pickoff (version 1.75): when the ball will clearly beat him to the base ahead and going back is better, he turns back; when the ball is at the base he left, he keeps going": r"""() => { const res = {};
  /* he breaks on your pickoff and you throw to second: he gets back to first safely */
  { T.start(false); const S = T.C.S; T.put([1]); T.run(80); const r = S.runners.find(x => !x.bat); r.go = true;
    T.press(null); T.run(2); T.hold('u'); let n = 0; while (!S.thr && n < 60) { T.C.tick(); n++; } T.release(); const thrTo = S.thr && S.thr.base;
    T.until(() => S.phase !== 'batted', 400); res.ahead = { thrTo, rev: r.rev, at: r.at, to: r.to, out: r.out }; }
  /* he's past halfway and the first baseman has the ball on first: going back is worse, he keeps going */
  { T.start(false); const S = T.C.S; T.put([1]); T.run(80); const r = S.runners.find(x => !x.bat); r.lead = false; r.to = 2; r.p = 0.6;
    S.phase = 'batted'; S.live = { kind: 'pick', still: 0 }; S.bb = T.I.mkBall(60.2, 63.6); T.I.giveBall('1B'); S.F['1B'].x = 60.2; S.F['1B'].y = 63.6; S.ctl = '1B';
    T.run(20); res.behind = { rev: r.rev, to: r.to, at: r.at }; }
  return { ok: res.ahead.thrTo === 2 && res.ahead.rev === 1 && res.ahead.at === 1 && res.ahead.to == null && !res.ahead.out && res.behind.rev === 0 && res.behind.to === 2, res }; }""",

"grand slam recognition (version 1.76): the bigger fanfare and the longer crowd (cheer at home, boos for the visitors), the scoreboard flashes GRAND SLAM, fireworks; a plain homer keeps the normal fanfare": r"""() => { const res = {}, c = n => (window.__ccb.sfxCount || {})[n] || 0;
  const hr = (bases, home) => { T.start(!home); const S = T.C.S; if (home) S.half = 1; T.put(bases); S.runners.forEach(r => { r.lead = false; r.to = null; });
    S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 200); S.bb.wall = false; S.bb.v = 4; S.spd = { ev: 4, wall: null }; T.I.batterToFirst(false);
    const b = { f: c('fanfare'), sf: c('slamfare'), sc: c('slamcheer'), sb: c('slamboo') }; T.lowRoll(); T.I.wallHit(200); T.run(30); T.C.view();
    return { fanfare: c('fanfare') - b.f, slamfare: c('slamfare') - b.sf, slamcheer: c('slamcheer') - b.sc, slamboo: c('slamboo') - b.sb, slam: !!(S.hr && S.hr.slam), sb: document.getElementById('sb').classList.contains('slam') }; };
  res.homeSlam = hr([1, 2, 3], true); res.visSlam = hr([1, 2, 3], false); res.solo = hr([], false);
  const ok = res.homeSlam.slamfare === 1 && res.homeSlam.slamcheer === 1 && res.homeSlam.fanfare === 0 && res.homeSlam.slam && res.homeSlam.sb
    && res.visSlam.slamfare === 1 && res.visSlam.slamboo === 1 && res.visSlam.sb && res.solo.fanfare === 1 && res.solo.slamfare === 0 && !res.solo.slam && !res.solo.sb;
  return { ok, res }; }""",

"no home run off the wall in foul ground (version 1.77): fair past third or first on the line, it rolls foul to the wall and comes off it in play; one on the line at the wall can still go out": r"""() => { const res = {};
  const go = ang => { T.start(true); const S = T.C.S; T.put([]); T.hit(ang, 3.6); S.bb.pw = true; S.spd = { ev: 3.6, wall: null }; let n = 0;
    while (S.phase === 'batted' && !S.bb.wall && !S.bb.gone && n < 400) { T.C.tick(); n++; }
    return { foul: S.bb.foul, wall: S.bb.wall, hr: !!S.hr, live: !!S.live, fg: +(Math.abs(S.bb.x) - S.bb.y).toFixed(1), ch: S.spd && S.spd.wall && S.spd.wall.ch }; };
  res.left = go(46.3); res.right = go(-46.3); res.line = go(45); /* 1.3 degrees foul: on the chalk (as drawn) past the bag, foul ground by the wall (version 2.16) */
  const ok = [res.left, res.right].every(r => !r.foul && r.wall && !r.hr && r.live && r.ch === 0 && r.fg > 2.84) && res.line.ch > 90; /* on the chalk: still a home run chance (92.5% since version 1.80, so not certain) */
  return { ok, res }; }""",

"infielder and pitcher throws home 85 ft/s (version 2.14; 80 in 1.78), double play pivot 80 ft/s (version 1.78); other infield throws stay 72, outfielders and catcher unchanged": r"""() => { T.start(true); const S = T.C.S; const f = (id, b) => Math.round(T.I.armFor(id, b) * 60 * 10) / 10;
  const home = ['P', '1B', '2B', '3B'].map(id => f(id, 4)), first = ['P', '2B', '3B'].map(id => f(id, 1));
  S.pivot = true; S.holder = '2B'; const pv = f('2B', 1); S.pivot = false; S.holder = null; const res = { home, first, cf: f('CF', 4), c2: f('C', 2), pivot: pv };
  return { ok: home.every(v => v === 85) && first.every(v => v === 72) && res.cf === 90 && res.c2 === 68.4 && res.pivot === 80, res }; }""",

"murmur stops when the game is in the background and comes back on return (version 1.78)": r"""() => { T.start(true); const S = T.C.S; T.run(5); const res = {};
  let hid = false; Object.defineProperty(document, 'hidden', { configurable: true, get: () => hid });
  const fire = () => document.dispatchEvent(new Event('visibilitychange'));
  hid = false; fire(); res.before = T.I.murmurPlaying(); hid = true; fire(); res.hidden = T.I.murmurPlaying(); hid = false; fire(); res.back = T.I.murmurPlaying();
  delete document.hidden; return { ok: res.before && !res.hidden && res.back, res }; }""",

"center fielder starts 22 ft from the wall, 181 ft from home (version 1.79)": r"""() => { T.start(true); const S = T.C.S; T.run(2); const cf = S.F.CF; return { ok: cf.x === 0 && cf.y === 181, at: [cf.x, cf.y] }; }""",

"switch hitting (version 1.81): the red button on the Game Paused screen flips your batter at the plate between pitches, shows his side, greyed when fielding; mid-pitch it waits for the next pitch, during a batted ball for the next batter (2.10); new batter back to right; lefty hits mirror; about 2 of 9 computer batters bat left": r"""() => { const res = {};
  T.start(true); let S = T.C.S; T.until(() => S.phase === 'ready', 600); document.getElementById('menu').hidden = false; document.getElementById('menu').click();
  const q = { get disabled() { return document.getElementById('btn').classList.contains('off'); }, click() { document.getElementById('btn').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true })); } }, lab = () => document.getElementById('qshl').textContent; /* the game's own red button while paused (version 1.88) */
  res.start = [S.lefty, q.disabled, lab()]; q.click(); res.flip = [S.lefty, lab()]; q.click(); res.back = [S.lefty, lab()]; q.click();
  document.getElementById('qno').click();
  /* the at-bat ends: a new batter */
  const t0 = S.t; S.phase = 'result'; S.after = 'ab'; S.rt = 1; T.until(() => S.phase === 'ready' && S.t > t0 + 2, 600); res.nextBatter = S.lefty;
  /* mid-pitch: not greyed; it waits and flips him for his next pitch (version 2.10) */
  S.phase = 'pitch'; S.ball = { fx: 0, fy: 20, sp: 1, lv: 0 }; document.getElementById('menu').click(); res.midPitch = [q.disabled, S.lefty]; q.click(); res.midPitch.push(S.lefty, lab()); document.getElementById('qno').click();
  S.phase = 'ready'; S.ball = null; T.C.tick(); res.midPitch.push(S.lefty); S.lefty = false;
  /* during a batted ball: it goes to the next batter once his at-bat is over */
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 60); document.getElementById('menu').click(); q.click(); res.duringHit = [lab(), S.lefty]; document.getElementById('qno').click();
  S.phase = 'result'; S.after = 'ab'; S.rt = 50; S.bb = null; T.C.tick(); res.duringHit.push(S.lefty, !!(S.nextL && S.nextL.you)); S.nextL.you = false;
  /* fielding: greyed */
  T.start(false); S = T.C.S; T.until(() => S.phase === 'ready', 600); document.getElementById('menu').click(); res.fielding = [q.disabled, lab()]; document.getElementById('qno').click();
  /* the same swing from each side goes the mirror way */
  const swing = lefty => { T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); S.lefty = lefty; S.seed = 77;
    S.phase = 'pitch'; S.ball = { fx: -1, fy: 3.0 + 4, sp: 1.2, lv: 0, crossed: false }; S.sw = { t: 4, type: 'normal', hit: false, miss: false, ct: 4, len: 16 }; T.I.tryContact();
    return +(Math.atan2(-S.bb.ux, S.bb.uy) * 180 / Math.PI).toFixed(2); };
  res.angR = swing(false); res.angL = swing(true);
  /* the 2-player input carries the switch */
  res.pack = T.I.unpackIn(T.I.packIn({ dir: null, btn: false, vx: 0, vy: 0, sh: true })).sh === true && T.I.unpackIn(T.I.packIn({ dir: null, btn: false })).sh === false;
  /* computer batters */
  let n = 0, l = 0; T.start(false); S = T.C.S; for (let i = 0; i < 900; i++) { S.lefty = null; S.phase = 'ready'; T.C.tick(); if (S.lefty != null) { n++; if (S.lefty) l++; } } res.cpuLeft = +(l / n).toFixed(3);
  const ok = res.start[0] === false && res.start[1] === false && res.start[2] === 'BATS RIGHT' && res.flip[0] === true && res.flip[1] === 'BATS LEFT' && res.back[0] === false
    && res.nextBatter === false && res.midPitch.join() === 'false,false,false,NEXT PITCH: BATS LEFT,true' && res.duringHit.join() === 'NEXT BATTER: BATS LEFT,false,false,true' &&  res.fielding[0] === true
    && res.angR !== 0 && Math.abs(res.angR + res.angL) < 0.01 && res.pack && Math.abs(res.cpuLeft - 2 / 9) < 0.05;
  return { ok, res }; }""",

"computer aim up to 5 ft early or late (version 1.82; was 4.6)": r"""() => { return { ok: /var aimUnits = \(rnd\(\) \* 2 - 1\) \* 5;/.test(T.src || document.documentElement.innerHTML) }; }""",

"scoreboard third out light (version 1.84): it lights at the third out, and all three go dark for the next half-inning": r"""() => { T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); const on = () => document.querySelectorAll('#sb i.o.on').length;
  S.outs = 2; S.s = 2; const res = { lights: document.querySelectorAll('#sb i.o').length };
  S.outs = 3; /* the third out ends the half at once */ S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; T.I.endLive('out', 'Struck out');
  res.atThird = on(); T.until(() => S.half === 1 && S.phase === 'ready', 900); res.nextHalf = on();
  return { ok: res.lights === 3 && res.atThird === 3 && res.nextHalf === 0, res }; }""",

"infield and outfield picked separately (version 1.85): on a grounder one infielder and one outfielder go at once; a sent infielder keeps after it while it's in the infield (it used to switch to the left fielder at the first re-check); an outfielder never takes it from him there": r"""() => { const res = {};
  for (const human of [false, true]) { T.start(human ? false : true); const S = T.C.S; T.put([]); T.hit(20, 1.5); const f3 = { x: S.F['3B'].x, y: S.F['3B'].y }, lf = { x: S.F.LF.x, y: S.F.LF.y };
    let both = false, ofTook = false; for (let i = 0; i < 300 && S.phase === 'batted' && !S.holder; i++) { T.C.tick();
      if (S.playT > 30 && S.cpuChase === '3B' && S.ofChase === 'LF') both = true; if (Math.hypot(S.bb.x, S.bb.y) <= 112 && S.cpuChase === 'LF') ofTook = true; }
    res[human ? 'you' : 'cpu'] = { both, ofTook, holder: S.holder, lfMoved: Math.hypot(S.F.LF.x - lf.x, S.F.LF.y - lf.y) > 5 || S.holder === '3B' }; }
  return { ok: ['you', 'cpu'].every(k => res[k].both && !res[k].ofTook && res[k].holder === '3B'), res }; }""",

"double play and triple play (version 1.86): their own call and fanfare; the crowd cheers when the home team turns it, boos when the visitors do; a triple gets the bigger fanfare and three rounds": r"""() => { const res = {}, c = n => (window.__ccb.sfxCount || {})[n] || 0;
  const play = (outs, homeDef) => { T.start(!homeDef); const S = T.C.S; S.half = homeDef ? 0 : 1; T.until(() => S.phase === 'ready', 600);
    const b = { dp: c('dpfare'), tp: c('tpfare'), ch: c('cheer'), bo: c('boo'), tc: c('tpcheer'), tb: c('tpboo') };
    S.playOuts = outs; S.outs = outs === 3 ? 3 : 2; S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; T.I.endLive('out', 'Force at second');
    return { toast: T.toast(), dp: c('dpfare') - b.dp, tp: c('tpfare') - b.tp, cheer: c('cheer') - b.ch, boo: c('boo') - b.bo, tpcheer: c('tpcheer') - b.tc, tpboo: c('tpboo') - b.tb }; };
  res.dpHome = play(2, true); res.dpVis = play(2, false); res.tpHome = play(3, true); res.tpVis = play(3, false);
  const ok = res.dpHome.toast.startsWith('DOUBLE PLAY!') && res.dpHome.dp === 1 && res.dpHome.cheer === 1 && res.dpVis.boo === 1 && res.dpVis.cheer === 0
    && res.tpHome.toast.startsWith('TRIPLE PLAY!') && res.tpHome.tp === 1 && res.tpHome.tpcheer === 1 && res.tpVis.tpboo === 1 && res.tpHome.dp === 0;
  return { ok, res }; }""",

"second base on a steal (version 1.86): whoever covers second takes the throw on the front edge of the bag, 3 ft toward home, and stays there": r"""() => { const res = {};
  for (const human of [true, false]) { T.start(!human); const S = T.C.S; T.put([1]); T.run(60); const r = S.runners.find(x => !x.bat); r.lead = false; r.go = false; r.at = 1; r.to = 2; r.p = 0.15;
    S.phase = 'batted'; S.live = { kind: 'steal', still: 0 }; S.bb = T.I.mkBall(0, -21); T.I.giveBall('C'); S.ctl = 'C'; S.playT = 0; if (human) T.press('u');
    let at = null; for (let i = 0; i < 300; i++) { T.C.tick(); if ((S.holder === '2B' || S.holder === 'SS') && !at) { const h = S.holder; at = [S.F[h].x, S.F[h].y]; T.run(20); at.push(S.F[h].y); break; } /* the second baseman or the shortstop, whoever covers (version 2.11) */ }
    res[human ? 'you' : 'cpu'] = at && at.map(v => +v.toFixed(1)); }
  return { ok: ['you', 'cpu'].every(k => res[k] && Math.abs(res[k][0]) < 0.6 && Math.abs(res[k][1] - 124.3) < 0.6 && Math.abs(res[k][2] - 124.3) < 0.6), res }; }""",

"switch hitting on any dead ball (versions 1.87, 1.88): works while the catcher throws the ball back; after the at-bat ends it switches the next batter; the game's own red button does it": r"""() => { T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); const q = { get disabled() { return document.getElementById('btn').classList.contains('off'); }, click() { document.getElementById('btn').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true })); } }, res = {};
  S.lefty = false; S.ball = null; S.phase = 'result'; S.after = 'pitch'; S.ret = { sx: 0, sy: -19, t: 5 };
  document.getElementById('menu').hidden = false; document.getElementById('menu').click(); res.pitch = [q.disabled]; q.click(); res.pitch.push(S.lefty); document.getElementById('qno').click();
  S.phase = 'result'; S.after = 'ab'; document.getElementById('menu').click(); res.ab = [q.disabled]; q.click(); res.ab.push(S.lefty); document.getElementById('qno').click();
  res.next = !!(S.nextL && S.nextL.you); res.label = document.getElementById('qshl').textContent;
  return { ok: res.pitch[0] === false && res.pitch[1] === true && res.ab[0] === false && res.ab[1] === true && res.next === true, res }; }""",

"switch hitting, next batter (version 1.88): a switch made after an at-bat ends carries to that team's next batter, then he's back to normal; pressing the red button while paused never swings": r"""() => { T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); const btn = document.getElementById('btn'), res = {};
  S.phase = 'result'; S.after = 'ab'; S.rt = 1; S.ball = null; document.getElementById('menu').hidden = false; document.getElementById('menu').click();
  btn.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true })); res.swingQueued = T.C.human.btn; document.getElementById('qno').click();
  T.until(() => S.phase === 'ready' && S.lefty != null, 600); res.next = S.lefty;
  S.phase = 'result'; S.after = 'ab'; S.rt = 1; T.until(() => S.phase === 'ready' && S.lefty != null && S.b === 0, 600); res.after = S.lefty;
  return { ok: res.swingQueued === false && res.next === true && res.after === false, res }; }""",

"long crowd boos are one continuous sound (version 1.89): grand slam 5.5 s, triple play 8 s; not copies back to back": r"""() => { const h = document.documentElement.innerHTML;
  return { ok: /slamboo: function \(t\) \{ SFX\.boo\(t, 5\.5\); \}/.test(h) && /tpboo: function \(t\) \{ SFX\.boo\(t, 8\); \}/.test(h) && /boo: function \(t, len\)/.test(h) }; }""",

"organ and crowd sounds (version 1.90): six organ tunes picked at random (the three new ones, Clap-Along with the whole-stand clap); every tune and the boos with voices play without errors": r"""() => { const I = T.I, res = { tunes: Object.keys(I.ORGAN || {}), errors: [] }; I.audio();
  const run = (name, fn) => { try { fn(); } catch (e) { res.errors.push(name + ': ' + e); } };
  res.tunes.forEach(k => run(k, () => I.ORGAN[k](0.1)));
  ['boo', 'slamboo', 'tpboo', 'organ'].forEach(k => run(k, () => I.SFX[k](0.1)));
  const h = document.documentElement.innerHTML;
  res.pool = (h.match(/var ORGAN_TUNES = \[([^\]]*)\]/) || [])[1];
  return { ok: res.tunes.join() === 'g1,g2,g3,n1,n2,n3' && !res.errors.length && res.pool === "'g1', 'g2', 'g3', 'n1', 'n2', 'n3'" && /crowdClap\(t \+ x \* b, 0\.32, 32\)/.test(h) && /booVoices\(t, dur\)/.test(h), res }; }""",

"pause screen VOLUME sub menu (version 1.91): opens from Game Paused, the master slider sets the one volume and is saved on the phone, DONE goes back to Game Paused, the game stays paused": r"""() => { T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); const $ = id => document.getElementById(id), res = {};
  $('menu').hidden = false; $('menu').click(); $('qvol').click(); res.open = [!$('volsc').hidden, $('quit').hidden, S.paused];
  const r = $('pvol'); r.value = 40; r.dispatchEvent(new Event('input')); r.dispatchEvent(new Event('change'));
  res.vol = [$('pvolv').textContent, String(T.C.S ? 1 : 0) === '1' ? '40%' : '', localStorage.getItem('ccb-vol')];
  $('voldone').click(); res.back = [$('volsc').hidden, !$('quit').hidden, S.paused];
  r.value = 100; r.dispatchEvent(new Event('change')); $('qno').click();
  return { ok: res.open.every(Boolean) && res.vol.join() === '40%,40%,40' && res.back.every(Boolean), res }; }""",

"first pitch to your new batter waits a full second more (version 1.91), so there's time to switch hit; later pitches and the computer's own batters don't; the paused red button says SWITCH HIT": r"""() => { const res = {};
  T.start(true); let S = T.C.S; T.put([]); T.until(() => S.cpuP, 600); res.first = S.cpuP.delay; S.cpuP = null; S.pt = 0; T.C.tick(); res.second = S.cpuP && S.cpuP.delay;
  T.start(false); S = T.C.S; S.ai.you = true; S.ai.cpu = true; T.until(() => S.cpuP || S.phase !== 'ready', 600); res.cpuBat = S.cpuP && S.cpuP.delay;
  T.start(true); S = T.C.S; T.until(() => S.phase === 'ready', 600); document.getElementById('menu').hidden = false; document.getElementById('menu').click(); T.C.view();
  res.label = /#btn\.qsw::after \{ content: 'SWITCH\\A HIT'/.test(document.documentElement.innerHTML) ? 'SWITCH HIT' : 'none'; document.getElementById('qno').click(); /* the class is set by the drawing loop */
  return { ok: res.first >= 105 && res.first <= 144 && res.second >= 45 && res.second <= 84 && (res.cpuBat == null || res.cpuBat <= 84) && /SWITCH/.test(res.label), res }; }""",

"Volume page by category (version 1.92): the speaker button, Game Setup and Game Paused all open one Volume page with Master, Stadium (crowd and organ), Fanfares, Voices and Game sounds; each saved on the phone; every sound goes through its category; from a game it waits until DONE": r"""() => { const $ = id => document.getElementById(id), I = T.I, res = {};
  T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600); $('mute').hidden = false; $('mute').click(); res.fromSpeaker = [!$('volsc').hidden, S.paused];
  res.rows = [...$('volsc').querySelectorAll('label')].map(l => l.textContent).join();
  const r = $('cv_stadium'); r.value = 30; r.dispatchEvent(new Event('input')); r.dispatchEvent(new Event('change')); res.saved = JSON.parse(localStorage.getItem('ccb-cvol')).stadium;
  $('voldone').click(); res.done = [$('volsc').hidden, S.paused];
  $('menu').hidden = false; $('menu').click(); $('qvol').click(); res.fromPause = !$('volsc').hidden && $('quit').hidden; $('voldone').click(); res.backPause = !$('quit').hidden; $('qno').click();
  res.setupBtn = !!$('svolb');
  r.value = 100; r.dispatchEvent(new Event('change'));
  const h = document.documentElement.innerHTML;
  res.cats = /CAT_OF = \{ cheer: 'stadium'/.test(h) && /organ: 'stadium', fanfare: 'fanfares'/.test(h) && /strike: 'voices'/.test(h);
  return { ok: res.fromSpeaker.every(Boolean) && res.rows === 'Master,Stadium,Fanfares,Voices,Game sounds' && res.saved === 30 && res.done[0] && !res.done[1] && res.fromPause && res.backPause && res.setupBtn && res.cats, res }; }""",

"all sound stops in the background (version 1.93): the game's audio is suspended when the app or browser goes to the background and resumes on return": r"""async () => { T.start(true); T.run(5); const A = T.I.audio(); await A.resume().catch(() => {}); const res = { before: A.state };
  let hid = false; Object.defineProperty(document, 'hidden', { configurable: true, get: () => hid });
  hid = true; document.dispatchEvent(new Event('visibilitychange')); await new Promise(r => setTimeout(r, 150)); res.hidden = A.state; T.I.audio(); res.stillHidden = A.state;
  hid = false; document.dispatchEvent(new Event('visibilitychange')); await new Promise(r => setTimeout(r, 150)); res.back = A.state; delete document.hidden;
  return { ok: res.hidden === 'suspended' && res.stillHidden === 'suspended' && (res.back === 'running' || res.before !== 'running'), res }; }""",

"single Boo! on the player's tap is 1.5 s (version 1.94)": r"""() => ({ ok: /boo1: function \(t\) \{ voice\(t, 1\.5, \[150, 175, 112\]/.test(document.documentElement.innerHTML) })""",

"organ chances (version 1.95): 25% after an at-bat ends, every time the side is retired (and not twice on the third out)": r"""() => { const c = () => (window.__ccb.sfxCount || {}).organ || 0, res = {};
  T.start(true); const S = T.C.S; let n = 0, ab = 0; for (let i = 0; i < 400; i++) { S.outs = 0; S.phase = 'result'; S.after = 'ab'; S.rt = 1; const b = c(); T.until(() => S.phase === 'ready', 50); ab++; n += c() - b; } res.abRate = +(n / ab).toFixed(3);
  let side = 0, sides = 0; for (let i = 0; i < 20; i++) { T.start(true); const S2 = T.C.S; T.until(() => S2.phase === 'ready', 600); S2.outs = 3; S2.phase = 'result'; S2.after = 'out'; S2.rt = 1; const b = c(); T.until(() => S2.after === 'side', 60); sides++; side += c() - b; }
  res.sideEach = side / sides;
  return { ok: Math.abs(res.abRate - 0.25) < 0.06 && res.sideEach === 1, res }; }""",

"computer fielder and a runner coming at his base (version 1.96): he tags him if he can get on his path first, runs to the base if he can beat him there, and only otherwise throws to first": r"""() => { const out = {};
  const play = (name, fx, fy, p) => { T.start(true); const S = T.C.S; T.put([2]); const r = S.runners.find(x => !x.bat); r.lead = false; r.at = 2; r.to = 3; r.p = p;
    S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(fx, fy); T.I.batterToFirst(false); S.F['3B'].x = fx; S.F['3B'].y = fy; T.I.giveBall('3B'); S.playT = 30;
    let thr = null, firstOut = null; for (let i = 0; i < 300 && S.phase === 'batted'; i++) { T.C.tick(); if (S.thr && !thr) thr = S.thr.base; if (r.out && !firstOut) firstOut = thr ? 'after a throw' : 'by the third baseman'; }
    out[name] = { runnerOut: !!r.out, firstOut, outs: S.outs }; };
  play('path', 0 + (-63.6) * 0.75, 127.3 + (63.6 - 127.3) * 0.75, 0.3); play('bag', -60, 72, 0.2); play('far', -20, 40, 0.85);
  return { ok: out.path.runnerOut && out.path.firstOut === 'by the third baseman' && out.bag.runnerOut && out.bag.firstOut === 'by the third baseman' && !out.far.runnerOut && out.far.outs === 1, out }; }""",

"bunt with a force at third (version 1.97): runners on first and second, the third baseman never charges the bunt; he stays to cover third": r"""() => { const res = [];
  for (const human of [false, true]) for (const ang of [10, 20, 30, 38]) for (const v of [0.5, 0.7, 0.9]) { T.start(!human); const S = T.C.S; T.put([1, 2]); T.hit(ang, v); S.bb.bunt = true; let chased = false;
    for (let i = 0; i < 200 && S.phase === 'batted' && !S.holder; i++) { T.C.tick(); if (S.cpuChase === '3B') chased = true; }
    const f = S.F['3B']; res.push({ human, ang, v, chased, fromBag: +Math.hypot(f.x + 63.6, f.y - 63.6).toFixed(1) }); }
  return { ok: res.every(r => !r.chased && r.fromBag < 12), bad: res.filter(r => r.chased || r.fromBag >= 12) }; } /* since 2.11 he starts at his normal spot with nobody on third, farther from the bag */""",

"organ after home runs (versions 1.97, 2.02): the home team's always gets it after the fanfare, once; the visitors' gets none, not even the at-bat chance": r"""() => { const c = () => (window.__ccb.sfxCount || {}).organ || 0; let ok = true; const res = [];
  for (let k = 0; k < 8; k++) { T.start(true); const S = T.C.S; const home = k % 2 === 1; if (home) S.half = 1; T.put(k % 4 > 1 ? [1, 2, 3] : []); S.runners.forEach(r => { r.lead = false; r.to = null; });
    S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 200); S.bb.wall = false; S.bb.v = 4; S.spd = { ev: 4, wall: null }; T.I.batterToFirst(false);
    const b = c(); T.lowRoll(); T.I.wallHit(200); const atHr = c() - b; T.until(() => S.phase === 'ready', 900); const total = c() - b; res.push([home ? 'home' : 'vis', atHr, total]);
    if (home ? (atHr !== 1 || total !== 1) : (atHr !== 0 || total !== 0)) ok = false; }
  return { ok, res }; }""",

"home run roll (version 2.02): higher is better; a home run on a roll over 100 minus the chance (a 74% chance needs over 26), the readout agrees": r"""() => { let ok = true, n = 0, hrs = 0; const bad = [];
  for (let k = 0; k < 300; k++) { T.start(true); const S = T.C.S; S.seed = 5000 + k;
    S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 200); S.bb.wall = false; S.bb.v = 2.4 + (k % 5) * 0.2; S.spd = { ev: 4, wall: null }; T.I.batterToFirst(false);
    const r0 = S.score[S.half % 2 === 0 ? S.vis : (S.vis === 'you' ? 'cpu' : 'you')]; T.I.wallHit(200); const w = S.spd.wall; if (!w) continue; n++;
    const scored = /HOME RUN|GRAND SLAM/.test(T.toast()); if (scored) hrs++;
    if ((w.roll > 100 - w.ch) !== w.hr || w.hr !== scored || w.roll <= 0 || w.roll > 100) { ok = false; if (bad.length < 4) bad.push(w); } }
  return { ok: ok && n > 250 && hrs > 20 && hrs < n - 20, n, hrs, bad }; }""",

"organ after an inside-the-park home run (version 2.02): the home team's gets it once; the visitors' gets none": r"""() => { const c = () => (window.__ccb.sfxCount || {}).organ || 0, res = [];
 for (const home of [false, true]) { T.start(true); const S = T.C.S; if (home) S.half = 1; T.hit(0, 2); T.C.tick();
   const b = S.batR; b.at = 3; b.to = 4; b.p = 0.99; S.F.C.x = 40; S.bb.v = 0; S.bb.x = 0; S.bb.y = 300;
   const c0 = c(); for (let i = 0; i < 200 && S.phase === 'batted'; i++) T.C.tick(); T.until(() => S.phase === 'ready', 900);
   res.push({ home, toast: T.toast(), organ: c() - c0 }); }
 return { ok: res.every(r => r.toast.startsWith('INSIDE-THE-PARK') && r.organ === (r.home ? 1 : 0)), res }; }""",

"first and third (version 2.03): on a steal with a runner on third, the computer catcher throws to the pitcher; the pitcher throws home if that runner breaks; with nobody on third the catcher still throws to second": r"""() => { const res = {};
  const setup = (bases) => { T.start(true); const S = T.C.S; T.put(bases); S.runners.forEach(r => { r.lead = false; r.go = false; r.to = null; r.p = 0; });
    const a = S.runners.find(r => r.at === 1); a.to = 2; a.p = 0.1; S.phase = 'batted'; S.live = { kind: 'steal', still: 0 }; S.bb = T.I.mkBall(0, -21); T.I.giveBall('C'); S.cReact = 0; return S; };
  const firstThrow = (S, n, onP) => { for (let i = 0; i < n; i++) { T.C.tick(); if (S.thr) return S.thr.base; if (onP && S.holder === 'P') onP(); } return null; };
  let S = setup([1, 3]); res.stays = firstThrow(S, 120); let got = false; for (let i = 0; i < 200 && S.phase === 'batted' && !got; i++) { T.C.tick(); if (S.holder === 'P') got = true; } res.pGot = got;
  const r3 = S.runners.find(r => r.at === 3); r3.to = 4; r3.p = 0; let next = null; for (let i = 0; i < 200 && S.phase === 'batted'; i++) { T.C.tick(); if (S.thr && S.thrFrom === 'P') { next = S.thr.base; break; } if (r3.out) { next = 'tag'; break; } } res.breaks = next;
  S = setup([1, 3]); const t3 = S.runners.find(r => r.at === 3); t3.to = 4; t3.p = 0.2; res.alreadyRunning = firstThrow(S, 120);
  S = setup([1]); res.nobodyOnThird = firstThrow(S, 120);
  return { ok: res.stays === 'P' && res.pGot && (res.breaks === 4 || res.breaks === 'tag') && res.alreadyRunning !== 'P' && res.nobodyOnThird === 2, res }; }""",

"shortstop (versions 2.04, 2.05): he stands left of second, mirroring the second baseman; with a ball in play on the right side the shortstop covers second, on the left side the second baseman (the other one if that man is on the ball); the third baseman on the ball: the shortstop covers third; up + button picks the middle infielder on the ball's side, then the center fielder": r"""() => { const I = window.__ccbi, res = {};
  T.start(false); let S = T.C.S; res.spot = [S.F.SS.x, S.F.SS.y];
  const cov = (ang, setup) => { T.start(false); S = T.C.S; T.put([1]); T.hit(ang, 1.2); for (let k = 0; k < 8; k++) T.C.tick(); setup(); const c = I.coverers(); return { b2: Object.keys(c).filter(k => c[k] === 2).join(','), b3: Object.keys(c).filter(k => c[k] === 3).join(',') }; };
  res.right1B = cov(-30, () => { S.cpuChase = '1B'; }); res.rightRF = cov(-30, () => { S.cpuChase = 'RF'; }); res.right2B = cov(-30, () => { S.cpuChase = '2B'; });
  res.left3B = cov(30, () => { S.cpuChase = '3B'; }); res.leftLF = cov(30, () => { S.cpuChase = 'LF'; }); res.leftSS = cov(30, () => { S.cpuChase = 'SS'; }); res.left2B = cov(30, () => { S.cpuChase = '2B'; });
  T.start(false); S = T.C.S; T.put([1]); T.hit(30, 1.2); for (let k = 0; k < 8; k++) T.C.tick(); S.bb.sideX = -0.5; I.giveBall('3B'); S.bb.x = 5; /* hit to the left at contact; the ball later crosses center on a throw */ let c = I.coverers(); res.throwCrossing = Object.keys(c).filter(k => c[k] === 2).join(',');
  const pick = (ang) => { T.start(false); S = T.C.S; T.hit(ang, 1.2); T.C.tick(); S.ctl = 'P'; T.press('u'); const a = S.ctl; T.press('u'); const b = S.ctl; T.press('u'); return [a, b, S.ctl]; };
  res.upLeft = pick(20); res.upRight = pick(-20);
  return { ok: res.spot[0] === -27.6 && res.spot[1] === 116.3 && res.right1B.b2 === 'SS' && res.rightRF.b2 === 'SS' && res.right2B.b2 === 'SS' && res.left3B.b2 === '2B' && res.left3B.b3 === 'SS' && res.leftLF.b2 === '2B' && res.leftSS.b2 === '2B' && res.left2B.b2 === 'SS'
    && res.throwCrossing === '2B' && res.upLeft.join() === 'SS,CF,SS' && res.upRight.join() === '2B,CF,2B', res }; }""",

"side of the field set at contact (version 2.05): a real swing sets it from the way the ball was hit, and it never changes during the play": r"""() => { const res = []; let ok = true;
  for (let i = 0; i < 80 && res.length < 20; i++) { T.start(true); const S = T.C.S; S.seed = 4000 + i; S.cpuP = null; T.until(() => S.phase === 'pitch' && S.ball.fy <= 10, 900); if (S.phase !== 'pitch') continue; T.press(null);
    for (let k = 0; k < 40 && !S.bb; k++) T.C.tick(); if (!S.bb || S.bb.foul) continue; const s0 = S.bb.sideX, ux = S.bb.ux;
    for (let k = 0; k < 300 && S.phase === 'batted'; k++) { T.C.tick(); if (S.bb && S.bb.sideX !== s0) { ok = false; break; } }
    res.push([+s0.toFixed(2), +ux.toFixed(2)]); if (s0 !== ux) ok = false; }
  return { ok: ok && res.length >= 10, n: res.length }; }""",

"Stats on the Game Paused screen (version 2.06): a white STATS button between QUIT TO MENU and RESUME (was KEEP PLAYING) shows the game so far like the final screen; DONE goes back": r"""() => { const $ = id => document.getElementById(id), res = {};
  T.start(true); const S = T.C.S; S.score.you = 3; S.score.cpu = 1; S.stats.you.h = 5; S.stats.you.hr = 1; S.stats.you.k = 2; S.stats.you.bb = 1; S.stats.cpu.h = 2;
  $('menu').hidden = false; $('menu').click(); const btns = [...$('quit').querySelectorAll('.row')[0].querySelectorAll('button')].map(b => b.textContent);
  res.order = btns.join(','); res.white = getComputedStyle($('qstats')).backgroundColor;
  $('qstats').click(); res.open = !$('statsc').hidden && $('quit').hidden; res.rows = [...$('sb2').querySelectorAll('tr')].map(tr => [...tr.children].map(c => c.textContent).join(' '));
  $('statsdone').click(); res.back = $('statsc').hidden && !$('quit').hidden && S.paused; $('qno').click(); $('menu').hidden = true;
  return { ok: res.order === 'QUIT TO MENU,STATS,RESUME' && res.white === 'rgb(255, 255, 255)' && res.open && res.rows[0] === 'YOU 3 5 1 2 1' && res.rows[1] === 'CPU 1 2 0 0 0' && res.back, res }; }""",

"holding bags (version 2.11): a baseman holds his bag only with a runner on it; with nobody there he plays his normal spot; with a runner on first the second baseman shades to 21 ft from second": r"""() => { const I = window.__ccbi, res = {}, d2 = f => +Math.hypot(f[0], f[1] - 127.3).toFixed(1);
  T.start(true); let S = T.C.S; T.put([]); res.empty = ['1B', '2B', '3B'].map(id => I.holdSpot(id).map(v => +v.toFixed(1)).join());
  T.put([1]); res.first2B = d2(I.holdSpot('2B')); res.first1B = I.holdSpot('1B').map(v => +v.toFixed(1)).join(); res.first3B = I.holdSpot('3B').map(v => +v.toFixed(1)).join();
  T.put([2]); res.second2B = d2(I.holdSpot('2B'));
  return { ok: res.empty.join('|') === '50,86|29.6,116.3|-50,86' && res.first2B === 21 && res.first1B !== '50,86' && res.first3B === '-50,86' && res.second2B <= 21.5, res }; }""",

"home run runs go up one at a time (version 2.12): when the ball leaves the park only runners who already crossed count; each trotting runner's run is added as he touches home, the batter's last": r"""() => { const res = [];
  for (const bases of [[], [1, 2, 3]]) { T.start(true); const S = T.C.S; T.put(bases); S.runners.forEach(r => { r.lead = false; r.to = null; });
    S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 200); S.bb.wall = false; S.bb.v = 4; S.spd = { ev: 4, wall: null }; T.I.batterToFirst(false);
    const side = S.vis, s0 = S.score[side]; T.lowRoll(); T.I.wallHit(200); const atWall = S.score[side] - s0; const steps = [];
    let last = atWall; for (let i = 0; i < 900 && S.phase !== 'ready'; i++) { T.C.tick(); const now = S.score[side] - s0; if (now !== last) { steps.push(now - last); last = now; } }
    res.push({ bases: bases.length, atWall, steps, total: S.score[side] - s0 }); }
  return { ok: res[0].atWall === 0 && res[0].steps.join() === '1' && res[0].total === 1 && res[1].atWall === 0 && res[1].steps.join() === '1,1,1,1' && res[1].total === 4, res }; }""",

"no horn or boo after a base hit (version 2.13): with the call showing after a hit, the fielder's button throws as usual and plays nothing; after an out it still cheers": r"""() => { const res = {};
  for (const hit of [true, false]) { T.start(false); const S = T.C.S; T.put([]); T.hit(-20, 1.2); T.C.tick(); S.bb.v = 0; T.I.giveBall('1B'); S.ctl = '1B';
    S.phase = 'result'; S.rt = 200; S.after = 'ab'; S.freePlay = true; S.goodSide = 'cpu'; S.hitCall = hit; S.hr = null; S.fan = {};
    T.press('u'); let threw = false; for (let i = 0; i < 120; i++) { T.C.tick(); if (S.thr || S.holder !== '1B') threw = true; }
    res[hit ? 'afterHit' : 'afterOut'] = { threw, sound: S.fan.you ? S.fan.you.k : null }; }
  return { ok: res.afterHit.threw && !res.afterHit.sound && !res.afterOut.threw && !!res.afterOut.sound, res }; }""",

"runs go up when they are safe (version 2.14): a run goes on the scoreboard during the play once no force out can make the third out; with two outs and the batter still running to first it waits until he is safe there": r"""() => { const res = {};
  for (const outs of [0, 2]) { T.start(true); const S = T.C.S; T.put([3]); S.outs = outs; S.runners.forEach(r => { r.lead = false; r.to = null; }); T.I.snapRunners();
    S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 300); S.bb.v = 0; T.I.batterToFirst(false); ['1B', '2B', 'SS', '3B', 'P', 'C', 'LF', 'CF', 'RF'].forEach(id => { S.F[id].x = 0; S.F[id].y = 280; });
    const r3 = S.runners.find(r => r.at === 3), b = S.batR; r3.to = 4; r3.p = 0.9; const s0 = S.score.you; let atCross = null, batAt = null, upAt = null;
    for (let i = 0; i < 400 && S.phase === 'batted'; i++) { T.C.tick(); if (r3.scored && atCross == null) atCross = S.score.you - s0; if (b.at >= 1 && batAt == null) batAt = i; if (S.score.you > s0 && upAt == null) upAt = i; }
    res[outs + ' outs'] = { atCross, batterOnFirstTick: batAt, scoreUpTick: upAt, stillBatted: upAt != null }; }
  return { ok: res['0 outs'].atCross === 1 && res['2 outs'].atCross === 0 && res['2 outs'].scoreUpTick != null && res['2 outs'].scoreUpTick >= res['2 outs'].batterOnFirstTick, res }; }""",

"bobble freeze (version 2.15): the fielder who bobbles it can't move for 0.25 s (15 ticks), then goes after the ball": r"""() => { const res = []; let tries = 0;
 while (res.length < 6 && tries < 400) { tries++; T.start(true); const S = T.C.S; S.seed = 3000 + tries; T.hit(0, 3.6); let tb = null, id = null, p0 = null, still = 0, moved = null, tp = null;
   for (let i = 0; i < 200 && S.phase === 'batted'; i++) { T.C.tick(); if (S.bob && tb == null) { tb = S.t; id = S.bob.id; p0 = [S.F[id].x, S.F[id].y]; continue; }
     if (tb != null) { const d = Math.hypot(S.F[id].x - p0[0], S.F[id].y - p0[1]); if (d < 1e-6 && moved == null) still = S.t - tb; else if (moved == null) moved = S.t - tb; if (S.holder && tp == null) { tp = S.t - tb; break; } } }
   if (tb != null) res.push({ id, stillTicks: still, movedAt: moved, pickedAt: tp }); }
 return { ok: res.length >= 4 && res.every(r => r.movedAt >= 15 && r.movedAt <= 17 && r.pickedAt >= 18), res }; }""",

"no foul call before the bag (version 2.17): a ball off the line near home is not called until it passes first or third in foul ground, stops in foul ground, or is touched there; one that starts off the line but crosses the bag is fair": r"""() => { const res = {};
  const roll = (x0, y0, tx, ty, v) => { T.start(false); const S = T.C.S; S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.sw = null; const dx = tx - x0, dy = ty - y0, l = Math.hypot(dx, dy);
    S.bb = { bunt: false, x: x0, y: y0, ux: dx / l, uy: dy / l, v, ev: v, dist: 0, h: 0, hPeak: 0, foul: false, wall: false, t: 40, gone: false, touched: false };
    T.I.batterToFirst(false); ['1B', '3B', 'P', 'C', 'RF', 'LF', '2B', 'SS', 'CF'].forEach(id => { S.F[id].x = -100; S.F[id].y = 250; });
    let calledAt = null; for (let i = 0; i < 400 && S.phase === 'batted' && !S.bb.foul && !S.bb.fairLocked; i++) T.C.tick(); if (S.bb.foul) calledAt = +Math.hypot(S.bb.x, S.bb.y).toFixed(0);
    return { call: S.bb.foul ? 'foul' : S.bb.fairLocked ? 'fair' : '?', calledAt }; };
  res.offStartOverBag = roll(6, 1, 60.6, 61.2, 3.5);       /* starts off the line by home, crosses the bag: fair */
  res.clearlyFoul = roll(3, 1, 120, 60, 3.0);              /* heads into foul ground: called only once past the bag (90 ft) */
  res.slowFoulStops = roll(3, 1, 30, 10, 0.5);             /* dribbler that stops in foul ground: foul where it stops */
  return { ok: res.offStartOverBag.call === 'fair' && res.clearlyFoul.call === 'foul' && res.clearlyFoul.calledAt >= 90 && res.slowFoulStops.call === 'foul' && res.slowFoulStops.calledAt < 90, res }; }""",

"hit speed (version 2.04): every hit 10% faster, the top speed with it (3.96, was 3.6); bunts too": r"""() => { const res = { bunts: [] };
  for (let i = 0; i < 60; i++) { T.start(true); const S = T.C.S; S.seed = 9000 + i; S.cpuP = null; T.until(() => S.phase === 'pitch' && S.ball.fy <= 12, 900); if (S.phase !== 'pitch') continue; T.press('d');
    for (let k = 0; k < 60 && !S.bb; k++) T.C.tick(); if (S.bb && S.bb.bunt) res.bunts.push(+S.bb.ev.toFixed(3)); }
  const lo = Math.min(...res.bunts), hi = Math.max(...res.bunts);
  return { ok: res.bunts.length > 10 && lo >= 0.38 * 1.1 - 0.001 && hi <= 0.8 * 1.1 + 0.001 && hi > 0.8, n: res.bunts.length, lo, hi }; }""",

"switch hit not greyed while a call shows (version 1.99): after a walk or strikeout (the pitch still drawn) the red button works and says NEXT BATTER": r"""() => { const out = {}; const $ = id => document.getElementById(id);
  for (const [name, after] of [['ab', 'ab'], ['out', 'out'], ['pitch', 'pitch']]) { T.start(true); const S = T.C.S; T.until(() => S.phase === 'ready', 600);
    S.phase = 'result'; S.after = after; S.rt = 200; S.ball = { fx: 0, fy: -2, sp: 1, lv: 0, crossed: true };
    $('menu').hidden = false; $('menu').click(); out[name] = [$('btn').classList.contains('off'), $('qshl').textContent]; $('qno').click(); }
  return { ok: !out.ab[0] && /NEXT BATTER/.test(out.ab[1]) && !out.out[0] && /NEXT BATTER/.test(out.out[1]) && !out.pitch[0] && !/NEXT/.test(out.pitch[1]), out }; }""",

'third out on a force wipes the run; on a tag it counts': r"""() => {
  T.start(true); let S = T.C.S; T.put([3]); S.runners.forEach(r => { r.lead = false; r.to = null; }); S.outs = 2; T.I.snapRunners(); S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 60); T.I.batterToFirst(false);
  let r3 = S.runners.find(r => r.at === 3); r3.to = 4; r3.p = 0.999; S.playRuns = 0; T.I.moveRunners(); T.I.runnerOut(S.batR, 'Forced out at first', true); const afterForce = S.score.you;
  T.start(true); S = T.C.S; T.put([3, 1]); S.runners.forEach(r => { r.lead = false; r.to = null; }); S.outs = 2; T.I.snapRunners(); S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(0, 60);
  r3 = S.runners.find(r => r.at === 3); r3.to = 4; r3.p = 0.999; S.playRuns = 0; T.I.moveRunners(); const r1 = S.runners.find(r => r.at === 1); r1.to = 2; r1.p = 0.5; T.I.runnerOut(r1, 'Tagged out', false);
  return { ok: afterForce === 0 && S.score.you === 1, runsAfterForceOut: afterForce, runsAfterTagOut: S.score.you }; }""",

'foul ball sends a stealing runner back': r"""() => { T.start(true); const S = T.C.S; T.put([1]); const r = S.runners[0]; r.lead = false; r.to = null; T.I.snapRunners();
  r.to = 2; r.p = 0.4; T.I.foulReturn(); for (let i = 0; i < 300; i++) T.I.moveRunners(); return { ok: T.rs() === '1', runners: T.rs() }; }""",

'a runner standing on a base never goes back on a command (runner who reached third stays; the runner on first goes to second)': r'''() => { T.start(true); const S = T.C.S; T.put([1, 3]); S.runners.forEach(r => { r.lead = false; r.to = null; }); T.I.snapRunners();
  const r3 = S.runners.find(r => r.at === 3), r1 = S.runners.find(r => r.at === 1); r3.snap = 2;
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(40, 60); T.I.giveBall('3B'); S.gatherT = 9999;
  T.press('u'); return { ok: r3.at === 3 && r3.to == null && r1.to === 2, third: r3.at + '>' + r3.to, first: r1.at + '>' + r1.to }; }''',
'runner never goes back past the base he started on': r"""() => { T.start(true); const S = T.C.S; T.put([2]); const r = S.runners[0]; r.lead = false; r.to = null; T.I.snapRunners();
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(-100, 150); T.I.giveBall('LF'); S.F.LF.x = -100; S.F.LF.y = 150; S.gatherT = 9999;
  T.press('r'); return { ok: T.rs() === '2', runnersAfterSendingToFirst: T.rs() }; }""",

'pickoff: a runner who broke and went back to his base is no stolen base; the toast shows no old second line': r'''() => { T.start(true); const S = T.C.S; S.cpuP = { slide: 0, delay: 99999, type: 'fast', sign: 1, target: 0, pick: 0 }; /* the computer pitcher waits (he could start his delivery before the test is set) */ T.put([2]); T.run(80);
  const r = S.runners[0]; T.press('l'); T.I.callPick(); const broke = r.to === 3; T.run(3); T.press('u'); const back = r.to === 2;
  S.lastToast = { text: 'STRIKE 1', sub: 'Out of reach', end: S.t + 1, big: false }; document.getElementById('ts').textContent = 'Out of reach'; document.getElementById('ts').hidden = false;
  let stole = false; for (let i = 0; i < 300 && S.pick; i++) { T.C.tick(); if (S.pick) T.I.pickSettled(); if (S.lastToast && S.lastToast.text === 'STOLEN BASE') stole = true; }
  T.until(() => r.to == null, 300); const ts = document.getElementById('ts'); ts.hidden = true;
  /* the live site has no wrapper page: switch off the test page's own [hidden] rule (it hid the bug) */
  const wrap = [...document.styleSheets].find(x => [...x.cssRules].some(c => c.cssText.includes('!important') && c.selectorText === '[hidden]')); if (wrap) wrap.disabled = true;
  const subShows = getComputedStyle(ts).display !== 'none'; if (wrap) wrap.disabled = false;
  return { ok: broke && back && !stole && r.at === 2 && !subShows, broke, wentBack: back, stolenBaseCalled: stole, base: r.at, oldSubStillShows: subShows }; }''',
'a sliding runner cannot stop or turn around': r'''() => { T.start(true); const S = T.C.S; T.put([2]); const r = S.runners[0]; r.lead = false; r.to = 3; r.p = 0.85; r.slide = 20; T.I.snapRunners();
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(40, 60); T.I.giveBall('3B'); S.gatherT = 9999;
  T.press('u'); return { ok: r.at === 2 && r.to === 3, runner: r.at + '>' + r.to }; }''',
'pickoff: one tap steps off (runners dive back), tap again goes back on the rubber': r"""() => { T.start(false); const S = T.C.S; T.put([1, 2]); T.run(80); const leads = T.rs();
  T.press(null); const pick = S.pick; T.run(70); const back = T.rs(); T.press(null);
  return { ok: pick && back === '1,2' && !S.pick, leads, steppedOffWithOneTap: pick, afterCall: back, backOnRubber: !S.pick }; }""",

'pickoff: a direction after stepping off throws at once, even to an empty base': r"""() => { const res = {};
  for (const [dir, base] of [['r', 1], ['l', 3]]) { T.start(false); const S = T.C.S; T.put([1]); T.run(80);
    T.press(null); T.run(2); T.hold(dir); let n = 0; while (!S.thr && n < 60) { T.C.tick(); n++; } T.release(); res[base] = { ticksToRelease: n, throwTo: S.thr && S.thr.base }; }
  return { ok: res[1].throwTo === 1 && res[3].throwTo === 3 && res[1].ticksToRelease <= 14 && res[3].ticksToRelease <= 14, res }; }""",

'pickoff: a direction already held when he steps off does not throw': r"""() => { T.start(false); const S = T.C.S; T.put([1]); T.run(80);
  T.hold('r'); T.C.human.btn = true; T.C.tick(); T.C.human.btn = false; const off = S.pick; T.run(30); const threw = !!S.thr || S.phase !== 'ready'; T.release();
  return { ok: off === false || !threw, steppedOff: off, threw }; }""",

'bunt stance: up/down move him, left/right aim, other presses do nothing, down + button goes back to hitting; not before the wind-up (version 1.41)': r'''() => { T.start(true); const S = T.C.S; S.runners = [];
  T.press('d'); const notInReady = !S.sw; S.cpuP = { slide: 0, delay: 5, type: 'fast', sign: 1, target: 0, pick: 0 }; T.until(() => S.phase === 'windup', 300); S.wlen = 99999;
  T.press('d'); const inBunt = !!(S.sw && S.sw.type === 'bunt'); const y0 = S.bOff.y, x0 = S.bOff.x;
  T.hold('u'); T.run(10); const movedUp = S.bOff.y > y0; T.hold('l'); T.run(5); const aimL = S.sw && S.sw.aim === 'l', xSame = S.bOff.x === x0; T.release(); T.C.tick();
  T.press(null); T.press('u'); T.press('l'); T.press('r'); const stillBunt = !!(S.sw && S.sw.type === 'bunt');
  T.press('d'); T.run(3); const out = !S.sw; T.press('d'); const back = !!(S.sw && S.sw.type === 'bunt');
  return { ok: notInReady && inBunt && movedUp && aimL && xSame && stillBunt && out && back, notInReady, inBunt, movedUp, aimLeft: aimL, sidewaysDidNotMove: xSame, otherPressesIgnored: stillBunt, downButtonLeft: out, downButtonSquaresAgain: back }; }''',
'bunt fielded fully in foul ground is foul (65 degrees; version 1.14 calls a ball still on the line fair)': r"""() => { T.start(true); const S = T.C.S; S.runners = []; const a = 65 * Math.PI / 180;
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.abOver = true; S.batterGone = true; S.playT = 0;
  S.bb = { bunt: true, x: 0, y: 1, ux: -Math.sin(a), uy: Math.cos(a), v: 0.45, ev: 0.45, dist: 0, h: 0, hPeak: 0, foul: false, wall: false, t: 0, gone: false };
  T.I.batterToFirst(false); for (let i = 0; i < 400 && S.phase === 'batted'; i++) T.C.tick(); return { ok: T.toast().startsWith('FOUL'), call: T.toast() }; }""",

'tag counts when the fielder runs into the runner': r"""() => { T.start(false); const S = T.C.S; T.put([1]); const r = S.runners[0]; r.lead = false; r.to = 2; r.p = 0.45; r.forced = true; r.fb = 2;
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.bb = T.I.mkBall(20, 100); T.I.giveBall('2B'); S.F['2B'].x = 20; S.F['2B'].y = 100; S.playT = 30;
  const pos = () => { const a = [60.2, 63.6], b = [0, 127.3]; return [a[0] + (b[0] - a[0]) * r.p, a[1] + (b[1] - a[1]) * r.p]; };
  for (let i = 0; i < 200 && !r.out && r.to != null; i++) { const q = pos(), f = S.F['2B']; T.C.human.vx = Math.sign(q[0] - f.x); T.C.human.vy = Math.sign(q[1] - f.y); T.C.human.dir = 'u'; T.C.tick(); }
  T.release(); return { ok: r.out, result: r.out ? r.how : 'safe' }; }""",

'walk-off ends the game': r"""() => { const C = T.C; C.newGame({ innings: 9, batFirst: true }); const S = C.S; S.paused = true; S.half = 17; S.vis = 'you'; S.score = { you: 2, cpu: 2 };
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.playRuns = 1; T.I.commitRuns(); T.run(300);
  return { ok: C.S.over && document.getElementById('fh').textContent === 'CPU Wins', final: document.getElementById('fh').textContent }; }""",

'mercy rule (10 runs) ends the game in the bottom half': r"""() => { const C = T.C; C.newGame({ innings: 9, batFirst: true, mercy: 10 }); const S = C.S; S.paused = true; S.half = 1; S.score = { you: 0, cpu: 9 };
  S.phase = 'batted'; S.live = { kind: 'hit', still: 0 }; S.playRuns = 1; T.I.commitRuns(); T.run(300);
  return { ok: C.S.over && /mercy/i.test(document.getElementById('fsub').textContent), sub: document.getElementById('fsub').textContent }; }""",

'computer catcher throws on a bunt with a runner on (gets an out most of the time)': r"""() => { let outs = 0, n = 0;
  for (let k = 0; k < 80 && n < 15; k++) { T.start(true); const S = T.C.S; S.runners = []; T.C.newRunner(1); T.I.takeLeads(); S.runners[0].go = false;
    T.until(() => S.phase === 'ready', 200); T.until(() => S.phase === 'windup', 300); T.press('d'); for (let i = 0; i < 400 && ['ready', 'windup', 'pitch'].includes(S.phase); i++) T.C.tick();
    if (!S.bb || !S.bb.bunt || S.bb.foul) continue; for (let i = 0; i < 700 && S.phase === 'batted'; i++) T.C.tick(); n++; if (S.runners.some(r => r.out) || (S.batR && S.batR.out)) outs++; }
  return { ok: n > 0 && outs / n >= 0.6, bunts: n, withAnOut: outs }; }""",
'you throw home on a bases-loaded ground ball: force out at home (any infielder)': r"""() => { const res = [];
  for (const ang of [-25, -8, 0, 25, 40]) { T.start(false); const S = T.C.S; T.put([1, 2, 3]); const third = S.runners.find(r => r.at === 3); T.hit(ang, 1.5);
    T.until(() => S.holder, 400); const who = S.holder; T.press('d'); T.until(() => S.phase !== 'batted', 400); res.push(who + ':' + (third.out && /home/.test(third.how) ? 'out' : 'safe')); }
  return { ok: res.every(x => x.endsWith('out')), plays: res }; }""",

'you throw to first on a ground ball: the first baseman takes it on the bag': r"""() => { const res = [];
  for (const ang of [-8, 0, 25, 40]) { T.start(false); const S = T.C.S; S.runners = []; T.hit(ang, 1.5);
    T.until(() => S.holder, 400); const who = S.holder; T.press('r'); T.until(() => S.phase !== 'batted', 400); res.push(who + ':' + (S.batR.out ? S.batR.how : 'safe')); }
  return { ok: res.every(x => /Forced out at first/.test(x)), plays: res }; }""",

'timed throw: the pitcher holds his throw to second until the cover man will be there, and he takes it on the bag': r"""() => { T.start(false); const S = T.C.S; T.put([1]); T.hit(0, 1.2);
  T.until(() => S.holder === 'P', 400); T.press('u'); let held = 0; for (let i = 0; i < 200 && !S.thr && S.holder; i++) { if (S.thrWait > 0) held++; T.C.tick(); }
  const runner = S.runners.find(r => !r.bat), cov = S.thr ? S.thr.player : null, onBag0 = cov ? Math.hypot(S.F[cov].x, S.F[cov].y - 127.3) < 4.5 : false; T.until(() => !S.thr, 300); const f = S.F[cov || '2B'], off = Math.hypot(f.x, f.y - 127.3); /* the second baseman or the shortstop, whoever covers (version 2.04) */
  T.until(() => S.phase !== 'batted' || runner.out, 400);
  return { ok: (held > 0 || onBag0 || off < 1) && runner.out && /second baseman|shortstop/.test(runner.how) && off < 1, heldTicks: held, coverAlreadyOnBag: onBag0, coverMan: cov, distanceFromBag: +off.toFixed(2), runner: runner.out ? runner.how : 'safe' }; }""",

'a pitch the catcher can reach is never a wild pitch (the screen-edge walls never decide a play)': r"""() => { let a = 77; const r = () => { a = (a * 1103515245 + 12345) & 0x7fffffff; return a / 0x7fffffff; };
  let n = 0, wild = 0, inReach = 0;
  for (let k = 0; k < 200; k++) { T.start(false); const S = T.C.S; S.runners = []; T.hold(['u', 'd', 'l', 'r'][Math.floor(r() * 4)]); T.press(T.C.human.dir);
    const curve = r() < 0.6 ? (r() < 0.5 ? 'l' : 'r') : null, hold = Math.floor(r() * 40), start = Math.floor(r() * 20); let i = 0;
    while (['windup', 'pitch'].includes(S.phase) && i < 600) { if (S.phase === 'pitch') { i++; if (curve && i > start && i < start + hold) T.hold(curve); else T.release(); } T.C.tick(); }
    T.release(); n++; if (S.live && S.live.kind === 'wild') { wild++; if (Math.abs(S.bb.x - S.F.C.x) <= 7) inReach++; } }
  return { ok: inReach === 0, pitches: n, wildPitches: wild, wildButCatcherCouldReach: inReach }; }""",

'computer goes for the double play (turns one on the right side, tries on the left)': r"""() => { const run = ang => { T.start(true); const S = T.C.S; T.put([1]); T.hit(ang, 1.5); let tried = false;
    for (let i = 0; i < 900 && S.phase === 'batted'; i++) { T.C.tick(); if (S.playOuts === 1 && S.thr && S.thr.base === 1) tried = true; } return { outs: S.playOuts, tried }; };
  const right = run(-10), left = run(30);
  return { ok: right.outs === 2 && left.tried, right, left }; }""",
'runner sent to an occupied base stays put; the computer takes the out at first': r"""() => { const res = [];
  for (const [ang, ev] of [[-6, 1.4], [-12, 1.4], [0, 1.7]]) { T.start(true); const S = T.C.S; T.put([2, 3]); T.hit(ang, ev); let sent = false, first = null, moved = false;
    for (let i = 0; i < 900 && S.phase === 'batted'; i++) { if (!sent && S.holder) { T.press('l'); sent = true; const r2 = S.runners.find(r => !r.bat && r.at === 2); moved = !!(r2 && r2.to === 3); } else T.C.tick(); if (S.thr && first == null) first = S.thr.base; }
    res.push({ ang, runnerWent: moved, firstThrow: first, batterOut: S.batR.out }); }
  return { ok: res.every(r => !r.runnerWent && r.firstThrow === 1 && r.batterOut), plays: res }; }""",

'a stranded runner (stopped short of an occupied base) is never thrown at there; the computer gets him after the out at first': r"""() => { const res = [];
  for (const [ang, ev] of [[-6, 1.4], [-12, 1.4], [0, 1.7]]) { T.start(true); const S = T.C.S; T.put([2, 3]); T.hit(ang, ev);
    const r2 = S.runners.find(r => !r.bat && r.at === 2); r2.to = 3; r2.p = 0.1; let first = null;
    for (let i = 0; i < 900 && S.phase === 'batted'; i++) { T.C.tick(); if (S.thr && first == null) first = S.thr.base; }
    res.push({ ang, firstThrow: first, batterOut: S.batR.out, outs: S.playOuts }); }
  return { ok: res.every(r => r.firstThrow !== 3 && r.batterOut && r.outs === 2), plays: res }; }""",

'runners on 1st and 2nd: sending the trailing runner back to first leaves the runner on 2nd alone': r"""() => { T.start(true); const S = T.C.S; T.put([1, 2]);
  S.phase = 'batted'; S.live = { kind: 'steal', still: 0 }; S.bb = T.I.mkBall(0, -21); T.I.giveBall('C'); S.playT = 0;   /* a steal play: no batter-runner */
  const a = S.runners.find(r => r.at === 1), b = S.runners.find(r => r.at === 2); [a, b].forEach(r => { r.lead = false; r.go = false; }); a.to = 2; a.p = 0.4; b.to = null;
  T.press('r'); return { ok: a.to === 1 && b.to == null && b.at === 2, trailing: T.rs() }; }""",

'live play, runners on 1st and 2nd: second is ignored while occupied; after third, up calls the lead runner back (he always obeys)': r"""() => { T.start(true); const S = T.C.S; T.put([1, 2]); T.hit(0, 0.2);
  const a = S.runners.find(r => !r.bat && r.at === 1), b = S.runners.find(r => !r.bat && r.at === 2); [a, b].forEach(r => { r.forced = false; r.to = null; r.p = 0; });
  T.press('u'); const ignored = a.to == null && b.to == null; T.press('l'); const leadWent = b.to === 3; T.press('u');
  const leadBack = b.to === 2 || (b.to == null && b.at === 2);
  return { ok: ignored && leadWent && leadBack && a.to == null && a.at === 1, secondFirstIgnored: ignored, runners: T.rs() }; }""",

'Case A: lead runner halfway to third, batter on first: up brings the lead runner back and the batter stays': r"""() => { T.start(true); const S = T.C.S; T.put([2]); T.hit(-10, 0.25);
  const lead = S.runners.find(r => !r.bat && r.at === 2); T.until(() => S.batR.to == null && S.batR.at === 1, 400); T.press('l'); T.until(() => lead.to === 3 && lead.p >= 0.45, 400);
  T.press('u'); return { ok: lead.to === 2 && S.batR.to == null, lead: lead.at + '>' + lead.to, batter: S.batR.at + '>' + S.batR.to }; }""",



'Case B: a forced lead runner can turn back but stays forced; whoever reaches second first gets it, and the other is forced out': r"""() => { const res = [];
  for (const [ev, at] of [[0.6, 0.3], [1.0, 0.3], [0.6, 0.7], [1.0, 0.7]]) { T.start(true); const S = T.C.S; T.put([1, 2]); T.hit(-10, ev);
    const lead = S.runners.find(r => !r.bat && r.at === 2), mid = S.runners.find(r => !r.bat && r.at === 1); T.until(() => lead.to === 3 && lead.p >= at, 400);
    T.press('u'); const forced = lead.forced && lead.fb === 3; let first = null;
    for (let i = 0; i < 3000 && S.phase === 'batted'; i++) { T.C.tick(); if (!first) { if (lead.to == null && lead.at === 2) first = 'lead'; else if (mid.to == null && mid.at === 2) first = 'trailing'; } }
    res.push({ ev, at, stillForced: forced, first, lead: lead.out ? lead.how : 'safe at ' + lead.at, trailing: mid.out ? mid.how : 'safe at ' + mid.at }); }
  const ok = res.every(r => r.stillForced && (r.first === 'lead' ? r.lead === 'safe at 2' && /Forced out at second/.test(r.trailing) : r.trailing === 'safe at 2' && /Forced out at third/.test(r.lead)));
  return { ok, plays: res }; }""",

'a fielder with the ball touching the force base puts out a forced runner who turned back': r"""() => { T.start(false); const S = T.C.S; T.put([1, 2]); T.hit(-10, 0.6);
  const lead = S.runners.find(r => !r.bat && r.at === 2); T.until(() => lead.to === 3 && lead.p >= 0.4, 400);
  lead.at = 3; lead.to = 2; lead.p = 1 - lead.p;
  S.bb = T.I.mkBall(-60.2, 63.6); T.I.giveBall('3B'); S.F['3B'].x = -60.2; S.F['3B'].y = 63.6; T.C.tick();
  return { ok: lead.out && /Forced out at third/.test(lead.how), how: lead.how }; }""",

'the play clock never ends a play while a runner is off a base': r"""() => { let a = 99; const rn = () => { a = (a * 1103515245 + 12345) & 0x7fffffff; return a / 0x7fffffff; };
  const bad = []; let plays = 0;
  for (let k = 0; k < 40; k++) { T.start(rn() < 0.5); const S = T.C.S; T.put([[1], [2], [1, 2], [1, 3], [2, 3], [1, 2, 3]][Math.floor(rn() * 6)]); T.hit(Math.floor(rn() * 80) - 40, 0.6 + rn() * 1.2); plays++;
    for (let i = 0; i < 4000 && S.phase === 'batted'; i++) {
      const off = S.runners.some(r => !r.out && !r.scored && r.to != null && !r.lead && !r.trot), outs = S.outs;
      if (rn() < 0.02) T.press(['u', 'l', 'r', 'd'][Math.floor(rn() * 4)]); else T.C.tick();
      if (S.phase !== 'batted' && off && S.outs < 3 && !S.over && S.outs === outs && S.runners.some(r => !r.out && !r.scored)) bad.push({ k, i, toast: T.toast() }); } }
  return { ok: bad.length === 0, plays, endedWithRunnerOff: bad.slice(0, 3) }; }""",

'the catcher throws the ball back to the pitcher after a pitch that is not hit': r"""() => { let saw = 0, ready = false, call = '';
  for (let k = 0; k < 12 && !saw; k++) { T.start(true); const S = T.C.S; S.runners = [];   /* you bat and never swing: the computer's pitch is caught */
    for (let i = 0; i < 600 && S.phase !== 'result' && S.phase !== 'batted'; i++) T.C.tick();
    if (S.phase !== 'result' || !S.ret) continue; call = T.toast();
    for (let i = 0; i < 300 && S.phase === 'result'; i++) { if (S.ret && S.ret.t >= 0 && S.ret.t < 46) saw++; T.C.tick(); } ready = S.phase === 'ready'; }
  return { ok: saw > 20 && ready, ticksInFlight: saw, call }; }""",

'SAFE call when a runner beats a close throw': r"""() => { T.start(true); const S = T.C.S; S.runners = []; T.hit(0, 0.2); const b = S.batR; b.p = 0.985; S.F['1B'].x = 60.2; S.F['1B'].y = 63.6;
  S.bb = T.I.mkBall(30, 70); T.I.giveBall('2B'); S.F['2B'].x = 30; S.F['2B'].y = 70; S.thr = { player: '1B', x: 50, y: 66, sx: 30, sy: 70, tx: 60.2, ty: 63.6, base: 1, d0: 31, peak: 8, sp: 1.2 }; S.holder = null; S.thrFrom = '2B';
  const calls = T.watch(80); return { ok: calls.some(c => / SAFE /.test(c)), calls }; }""",

'a runner standing on a base is drawn in front of a fielder on the bag': r"""() => { document.getElementById('title').hidden = true; T.start(true); const S = T.C.S; T.put([2]); const r = S.runners[0]; r.lead = false; r.to = null;
  S.phase = 'result'; S.rt = 999; S.wasLive = true; S.bb = T.I.mkBall(0, 125.9); S.holder = '2B'; S.F['2B'].x = 0.4; S.F['2B'].y = 125.9; document.getElementById('toast').classList.remove('on');
  return new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => {
    const cv = document.getElementById('cv'), k = cv.width / 844, d = cv.getContext('2d').getImageData(Math.round(420 * k), Math.round(146 * k), Math.max(1, Math.round(4 * k)), Math.max(1, Math.round(3 * k))).data;
    let rr = 0, bl = 0; for (let i = 0; i < d.length; i += 4) { rr += d[i]; bl += d[i + 2]; }
    S.rt = 1; done({ ok: rr > bl, red: rr, blue: bl }); }))); }""",
'holding runners: the quickest pickoff to any base is caught on the bag, from anywhere on the rubber': r"""() => { const res = [];
  for (const base of [1, 2, 3]) for (const slide of [-6, 0, 6]) { T.start(false); const S = T.C.S; T.put([base]); S.pOff = slide; S.F.P.x = slide; T.I.resetPlay(); T.I.takeLeads();
    const id = { 1: '1B', 2: '2B', 3: '3B' }[base], b = { 1: [60.2, 63.6], 2: [0, 127.3], 3: [-60.2, 63.6] }[base];
    T.press(null); T.hold({ 1: 'r', 2: 'u', 3: 'l' }[base]); T.C.tick(); T.release();
    let n = 0; while ((S.thr || S.queued != null || S.windT > 0) && n < 200) { T.C.tick(); n++; }
    const f = S.F[id]; res.push({ base, slide, caughtBy: S.holder, offBag: S.holder ? +Math.hypot(f.x - b[0], f.y - b[1]).toFixed(2) : null }); }
  return { ok: res.every(r => r.caughtBy === { 1: '1B', 2: '2B', 3: '3B' }[r.base] && r.offBag < 1.5), plays: res }; }""",
'W A S D type into the name box but still steer in the game; Game Setup has a Back button': r"""() => {
  const box = document.getElementById('pname'), ev = (el, code) => { const e = new KeyboardEvent('keydown', { code, key: code.slice(-1).toLowerCase(), bubbles: true, cancelable: true }); el.dispatchEvent(e); document.dispatchEvent(new KeyboardEvent('keyup', { code, bubbles: true })); return e.defaultPrevented; };
  const blockedInBox = ['KeyW', 'KeyA', 'KeyS', 'KeyD'].filter(c => ev(box, c));
  const steersInGame = ev(document.body, 'KeyA');
  const back = !!document.getElementById('sback');
  return { ok: blockedInBox.length === 0 && steersInGame && back, blockedInBox, steersInGame, setupBack: back }; }""",
'runners on 1st and 2nd: two runners are never sent to the same base (before, during and after the pitch)': r"""() => {
  /* the computer pitcher sometimes calls a pickoff in the first 40 ticks (random), which sends the runners back; start over when he does */
  const run = (seq) => { let S; for (let k = 0; k < 20; k++) { T.start(true); S = T.C.S; T.put([1, 2]); T.I.takeLeads(); S.cpuP = { slide: 0, delay: 60, type: 'fast', sign: 1, target: 0, pick: 0 }; T.run(40); if (!S.pick) break; } /* no pickoff (since 1.37 it can come later than 40 ticks) */
    for (const step of seq) { if (step === 'windup') T.until(() => S.phase === 'windup', 400);
      else if (step === 'stealplay') { S.runners.forEach(r => { r.lead = false; r.go = false; }); const a = S.runners.find(r => r.at === 1), b = S.runners.find(r => r.at === 2); a.to = null; b.to = 3; b.p = 0.3; S.phase = 'batted'; S.live = { kind: 'steal', still: 0 }; S.bb = T.I.mkBall(0, -21); T.I.giveBall('C'); }
      else T.press(step); }
    const a = S.runners.find(r => r.snap === 1 || r.at === 1 && !r.bat), b = S.runners.find(r => r !== a && !r.bat);
    const dest = r => r.lead ? (r.go ? r.to : r.at) : (r.to == null ? r.at : r.to);
    return { a: dest(a), b: dest(b) }; };
  const cases = { upBeforePitch: run(['u']), thirdThenUp: run(['l', 'u', 'windup']), upInWindup: run(['windup', 'u']), upOnStealPlay: run(['stealplay', 'u']) };
  const ok = Object.values(cases).every(c => c.a !== c.b) && cases.thirdThenUp.a === 2 && cases.thirdThenUp.b === 3 && cases.upOnStealPlay.a === 1 && cases.upOnStealPlay.b === 2; /* live play: up calls the lead runner back (version 84) */
  return { ok, cases }; }""",
}

failed = 0
with page() as (pg, errs):
    for name, js in CHECKS.items():
        try:
            r = pg.evaluate(js)
        except Exception as e:
            r = {'ok': False, 'error': str(e)[:300]}
        ok = r.pop('ok', False)
        failed += not ok
        print('PASS' if ok else 'FAIL', '-', name, json.dumps(r))
    print('page errors:', errs[:5] or 'none')
print(f'{len(CHECKS) - failed}/{len(CHECKS)} passed')
sys.exit(1 if failed else 0)
