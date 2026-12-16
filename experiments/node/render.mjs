import {bundle} from '@remotion/bundler';
import {selectComposition, renderMedia} from '@remotion/renderer';
import {mkdtempSync, readFileSync, rmSync, mkdirSync, copyFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {dirname, join} from 'node:path';
import {fileURLToPath} from 'node:url';

// Only called with a validated, locally constructed manifest by the experiment.
const input = JSON.parse(readFileSync(0, 'utf8'));
const scratch = mkdtempSync(join(tmpdir(), 'vizelune-render-'));
try {
  const publicDir = join(scratch, 'public');
  mkdirSync(publicDir);
  if (input.audioPath) copyFileSync(input.audioPath, join(publicDir, 'narration.wav'));
  if (input.diagramPath) copyFileSync(input.diagramPath, join(publicDir, 'diagram.svg'));
  const serveUrl = await bundle({
    entryPoint: join(dirname(fileURLToPath(import.meta.url)), 'scene.jsx'),
    outDir: join(scratch, 'bundle'), publicDir, onProgress: () => {}
  });
  const inputProps = {...input.scene, audio: Boolean(input.audioPath), diagram: Boolean(input.diagramPath)};
  const browserExecutable = '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser';
  const common = {serveUrl, inputProps, browserExecutable, chromeMode: 'chrome-for-testing', logLevel: 'error'};
  const composition = await selectComposition({...common, id: 'Experiment'});
  // No license key: local evaluation only; no usage API is called.
  await renderMedia({...common, composition, codec: 'h264', outputLocation: input.output,
    concurrency: 1, overwrite: false, timeoutInMilliseconds: 30000, x264Preset: 'ultrafast'});
} finally {
  rmSync(scratch, {recursive: true, force: true});
}
