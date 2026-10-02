/**
 * cortex-codeflow
 * ~~~~~~~~~~~~~~~
 * Node.js API wrapper for the cortex-codeflow Python engine.
 *
 * Requires:  pip install cortex-codeflow
 *
 * Usage (programmatic):
 *   const cortex = require('cortex-codeflow');
 *
 *   // Get the full call graph as a JS object
 *   const graph = await cortex.trace('/path/to/repo');
 *   console.log(graph);
 *
 *   // Get the structural map (map.jsonl entries)
 *   const map = await cortex.sync('/path/to/repo');
 *   console.log(map);
 */

'use strict';

const { execFile, execFileSync } = require('child_process');
const { promisify } = require('util');
const path = require('path');
const fs = require('fs');

const execFileAsync = promisify(execFile);

// ------------------------------------------------------------------
// Python detection
// ------------------------------------------------------------------

function findPython() {
  const candidates = ['python3', 'python'];
  for (const candidate of candidates) {
    try {
      const out = execFileSync(candidate, ['--version'], { encoding: 'utf8', stdio: 'pipe' });
      if (out.includes('3.')) return candidate;
    } catch (_) {}
  }
  throw new Error(
    '[cortex-codeflow] Python 3 is required. Install it from https://python.org'
  );
}

function checkCortexInstalled(python) {
  try {
    execFileSync(python, ['-m', 'cortex.cli', '--version'], { encoding: 'utf8', stdio: 'pipe' });
    return true;
  } catch (_) {
    return false;
  }
}

// ------------------------------------------------------------------
// Core API
// ------------------------------------------------------------------

/**
 * Build the cross-file call graph for a Python repository.
 *
 * @param {string}  repoPath  - Absolute or relative path to the repository root.
 * @param {object}  [opts]    - Options.
 * @param {string}  [opts.file]  - Restrict output to a specific file.
 * @param {number}  [opts.depth] - Traversal depth (default 1).
 * @returns {Promise<object>} Call graph: { "file.py": { symbols, calls, called_by } }
 */
async function trace(repoPath = '.', opts = {}) {
  const python = findPython();

  if (!checkCortexInstalled(python)) {
    throw new Error(
      '[cortex-codeflow] cortex-codeflow Python package not found.\n' +
      'Install it with:  pip install cortex-codeflow'
    );
  }

  const args = ['-m', 'cortex.cli', 'trace', path.resolve(repoPath), '--json'];
  if (opts.file) args.push('--file', opts.file);
  if (opts.depth) args.push('--depth', String(opts.depth));

  const { stdout } = await execFileAsync(python, args, { maxBuffer: 10 * 1024 * 1024 });
  return JSON.parse(stdout);
}

/**
 * Perform a full sync and return the parsed structural map.
 *
 * @param {string} repoPath - Absolute or relative path to the repository root.
 * @returns {Promise<Array>} Array of parsed file objects from map.jsonl.
 */
async function sync(repoPath = '.') {
  const python = findPython();

  if (!checkCortexInstalled(python)) {
    throw new Error(
      '[cortex-codeflow] cortex-codeflow Python package not found.\n' +
      'Install it with:  pip install cortex-codeflow'
    );
  }

  await execFileAsync(python, ['-m', 'cortex.cli', 'sync'], {
    cwd: path.resolve(repoPath),
    maxBuffer: 10 * 1024 * 1024,
  });

  const mapPath = path.join(path.resolve(repoPath), '.cortex', 'map.jsonl');
  if (!fs.existsSync(mapPath)) {
    throw new Error(`[cortex-codeflow] map.jsonl not found after sync at ${mapPath}`);
  }

  const lines = fs.readFileSync(mapPath, 'utf8').trim().split('\n');
  return lines
    .map((line) => { try { return JSON.parse(line); } catch (_) { return null; } })
    .filter(Boolean)
    .filter((entry) => !entry._protocol); // skip the protocol guard line
}

/**
 * Load an existing call graph from a previously synced repository.
 *
 * @param {string} repoPath - Absolute or relative path to the repository root.
 * @returns {object|null} The call graph object, or null if not synced yet.
 */
function loadGraph(repoPath = '.') {
  const graphPath = path.join(path.resolve(repoPath), '.cortex', 'callgraph.json');
  if (!fs.existsSync(graphPath)) return null;
  return JSON.parse(fs.readFileSync(graphPath, 'utf8'));
}

module.exports = { trace, sync, loadGraph, findPython, checkCortexInstalled };
