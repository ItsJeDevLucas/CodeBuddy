const vscode = require('vscode');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');

function buddyConfig() {
  const base = process.env.CODEBUDDY_HOME ||
    path.join(process.env.APPDATA || path.join(os.homedir(), '.config'), 'CodeBuddy');
  return JSON.parse(fs.readFileSync(path.join(base, 'config.json'), 'utf8'));
}

function send(document, selection, auto) {
  const diagnostics = vscode.languages.getDiagnostics(document.uri)
    .filter(d => d.severity <= vscode.DiagnosticSeverity.Warning)
    .map(d => `line ${d.range.start.line + 1}: ${d.message}`);
  const body = JSON.stringify({
    file: path.basename(document.fileName),
    language: document.languageId,
    text: document.getText().slice(0, 200000),
    selection: selection && !selection.isEmpty ? document.getText(selection).slice(0, 50000) : '',
    line: selection ? selection.active.line + 1 : null,
    diagnostics,
    auto,
  });
  let cfg;
  try {
    cfg = buddyConfig();
  } catch (e) {
    if (!auto) vscode.window.showWarningMessage('Start Code Buddy first.');
    return;
  }
  const req = http.request({
    host: '127.0.0.1', port: cfg.bridge_port || 8765, path: '/code', method: 'POST', timeout: 3000,
    headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body), 'X-Buddy-Token': cfg.token },
  }, res => {
    res.resume();
    if (res.statusCode !== 204 && !auto) vscode.window.showWarningMessage(`Code Buddy refused the request (${res.statusCode}).`);
  });
  req.on('error', () => { if (!auto) vscode.window.showWarningMessage('Code Buddy is not running.'); });
  req.on('timeout', () => req.destroy());
  req.end(body);
}

function activate(context) {
  context.subscriptions.push(
    vscode.commands.registerCommand('codeBuddy.help', () => {
      const editor = vscode.window.activeTextEditor;
      if (editor) send(editor.document, editor.selection, false);
    }),
    vscode.workspace.onDidSaveTextDocument(document => {
      if (!vscode.workspace.getConfiguration('codeBuddy').get('autoOnErrors')) return;
      // give the language server a moment to update diagnostics
      setTimeout(() => {
        const errors = vscode.languages.getDiagnostics(document.uri)
          .some(d => d.severity === vscode.DiagnosticSeverity.Error);
        if (errors) send(document, null, true);
      }, 1500);
    })
  );
}

module.exports = { activate, deactivate() {} };
