import { instance } from '@viz-js/viz';
import { createHighlighter } from 'shiki';
import katex from 'katex';
import { readFileSync } from 'node:fs';

const input = JSON.parse(readFileSync(0, 'utf8'));
if (input.kind === 'dot') {
  // DOT is constructed by Python from validated labels and identifiers only.
  const viz = await instance();
  process.stdout.write(viz.renderString(input.dot, {format: 'svg', engine: 'dot'}));
} else if (input.kind === 'screen') {
  const highlighter = await createHighlighter({
    themes: ['github-light'], langs: ['python', 'javascript', 'java', 'c', 'cpp', 'text']
  });
  let code = highlighter.codeToHtml(input.code, {
    lang: input.language, theme: 'github-light'
  });
  let n = 0;
  code = code.replace(/<span class="line">/g, (match) => {
    n++;
    return input.lines.includes(n) ? '<span class="line selected">' : match;
  });
  const math = input.math ? katex.renderToString(input.math, {
    throwOnError: true, trust: false, strict: 'error', maxExpand: 200, maxSize: 10, output: 'mathml'
  }) : '';
  highlighter.dispose();
  process.stdout.write(JSON.stringify({code, math}));
} else {
  throw new Error('Unsupported operation');
}
