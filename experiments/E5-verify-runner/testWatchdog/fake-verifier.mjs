import fs from 'node:fs';
const prompt = fs.readFileSync(0, 'utf8');
const block = prompt.slice(prompt.indexOf('# 対象の指摘'));
const m = block.match(/```json\r?\n([\s\S]*?)\r?\n```/);
const findings = JSON.parse(m[1]);
const kinds = [
  { severity: 'Important', event: 'reproduced', harm: 'yes', proof: 'L3', contract_unknown: false },
  { severity: 'Nit', event: 'reproduced', harm: 'unproven', proof: 'L2', contract_unknown: false },
  { severity: 'Nit', event: 'reproduced', harm: 'conditional', proof: 'L2', contract_unknown: true },
  { severity: 'Nit', event: 'reproduced', harm: 'none', proof: 'L2', contract_unknown: false },
  { severity: 'Important-env', event: 'unproven', harm: 'unproven', proof: 'L1', contract_unknown: false },
];
const v = findings.map((f, i) => ({ id: f.id, origin: 'review', location: f.file + ':' + f.line, env_blocked: false, reported_severity: f.severity, note: 'fake ' + i, ...kinds[i % kinds.length] }));
v.push({ id: Math.max(...findings.map(f => f.id)) + 1, origin: 'new', location: 'x.py:1', event: 'reproduced', harm: 'unproven', proof: 'L2', env_blocked: false, contract_unknown: true, severity: 'Nit', reported_severity: null, note: 'fake new' });
fs.mkdirSync('slop-exp', { recursive: true });
fs.writeFileSync('slop-exp/verdicts.json', JSON.stringify(v, null, 2));
fs.writeFileSync('slop-exp/report.md', '# fake report\n');
setInterval(() => {}, 1 << 30);  // never exits on its own
