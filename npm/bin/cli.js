#!/usr/bin/env node
/**
 * cortex-codeflow CLI
 * ~~~~~~~~~~~~~~~~~~~
 * npx cortex-codeflow <command> [options]
 *
 * Commands:
 *   trace [path]          Build and display the call graph
 *   sync  [path]          Perform a full architectural sync
 *   version               Print version
 *
 * Examples:
 *   npx cortex-codeflow trace .
 *   npx cortex-codeflow trace /path/to/repo --json
 *   npx cortex-codeflow sync .
 */

'use strict';

const { execFileSync, spawnSync } = require('child_process');
const path = require('path');
const { version } = require('../package.json');
const { findPython, checkCortexInstalled } = require('../index.js');

const [, , command, ...rest] = process.argv;

function printHelp() {
  console.log(`
  cortex-codeflow v${version}
  AST-driven codeflow analysis engine for LLM agents

  Usage: npx cortex-codeflow <command> [options]

  Commands:
    trace [path]     Build and print the cross-file call graph (default: .)
    sync  [path]     Full repo sync — generates .cortex/map.jsonl + callgraph.json
    version          Print version number

  Options (trace):
    --json           Output raw JSON instead of pretty-print
    --file <file>    Restrict output to a specific file
    --depth <n>      Traversal depth (default 1)

  Examples:
    npx cortex-codeflow trace .
    npx cortex-codeflow trace /my/repo --json
    npx cortex-codeflow trace . --file src/app.py --depth 2
    npx cortex-codeflow sync .
`);
}

function requirePythonCortex() {
  let python;
  try {
    python = findPython();
  } catch (e) {
    console.error(e.message);
    process.exit(1);
  }
  if (!checkCortexInstalled(python)) {
    console.error(
      '\n[cortex-codeflow] The cortex-codeflow Python package is required.\n' +
      'Install it with:\n\n    pip install cortex-codeflow\n'
    );
    process.exit(1);
  }
  return python;
}

switch (command) {
  case 'trace': {
    const python = requirePythonCortex();
    const targetPath = rest[0] && !rest[0].startsWith('--') ? rest.shift() : '.';
    const args = ['-m', 'cortex.cli', 'trace', path.resolve(targetPath), ...rest];
    const result = spawnSync(python, args, { stdio: 'inherit' });
    process.exit(result.status ?? 0);
    break;
  }

  case 'sync': {
    const python = requirePythonCortex();
    const targetPath = rest[0] && !rest[0].startsWith('--') ? rest.shift() : '.';
    const result = spawnSync(python, ['-m', 'cortex.cli', 'sync'], {
      cwd: path.resolve(targetPath),
      stdio: 'inherit',
    });
    process.exit(result.status ?? 0);
    break;
  }

  case 'version':
  case '--version':
  case '-v':
    console.log(`cortex-codeflow v${version}`);
    break;

  case 'help':
  case '--help':
  case '-h':
  case undefined:
    printHelp();
    break;

  default:
    console.error(`Unknown command: ${command}`);
    printHelp();
    process.exit(1);
}
