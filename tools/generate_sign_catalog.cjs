const path = require('node:path');
const { execFileSync } = require('node:child_process');

execFileSync('python', ['tools/build_signs.py'], {
  cwd: path.resolve(__dirname, '..'),
  stdio: 'inherit'
});
