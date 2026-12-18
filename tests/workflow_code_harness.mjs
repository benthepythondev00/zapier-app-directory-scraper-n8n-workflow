import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'zapier-app-directory-watch.json'), 'utf8')
);
const node = workflow.nodes.find((item) => item.name === 'Keep only new apps and build digest');
assert.ok(node, 'workflow must contain the Code node');
const code = node.parameters.jsCode;

const settings = {
  searchUrls: 'https://zapier.com/apps',
  maxResults: 25,
  dedupeDays: 30,
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};

function runCode(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    assert.equal(name, 'Set watch settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', code);
  return fn($input, $getWorkflowStaticData, $);
}

const sheets = {
  source: 'zapier-app-directory-scraper',
  kind: 'integrations',
  index: 1,
  title: 'Google Sheets',
  url: 'https://zapier.com/apps/google-sheets/integrations',
  description: 'Create, edit, and share spreadsheets wherever you are with Google Sheets, and get automated insights from your data.',
  input_url: 'https://zapier.com/apps',
  source_url: 'https://zapier.com/apps',
};
const gmail = {
  ...sheets,
  index: 2,
  title: 'Gmail',
  url: 'https://zapier.com/apps/gmail/integrations',
  description: 'One of the most popular email services.',
};
const slack = {
  ...sheets,
  index: 3,
  title: 'Slack',
  url: 'https://zapier.com/apps/slack/integrations',
  description: 'A platform for team communication.',
};

// First run: both apps are new, sorted by title, digest has real newlines and the Actor link.
const state = {};
let out = runCode([sheets, gmail], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 2);
assert.equal(out[0].json.subject, 'Zapier app directory: 2 new integrations');
assert.equal(out[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(out[0].json.apps[0].title, 'Gmail');
assert.equal(out[0].json.apps[0].app_key, 'zapier:zapier.com/apps/gmail/integrations');
assert.equal(out[0].json.apps[1].title, 'Google Sheets');
assert.equal(out[0].json.apps[1].index, 1);
assert.ok(out[0].json.digest.includes('\n\n1. Gmail\nhttps://zapier.com/apps/gmail/integrations'));
assert.ok(out[0].json.digest.includes('Powered by https://apify.com/benthepythondev/zapier-app-directory-scraper'));
assert.ok(state.zapierDirectorySeen['zapier:zapier.com/apps/gmail/integrations']);

// Second run with the same rows returns no items, so downstream nodes are skipped.
assert.deepEqual(runCode([sheets, gmail], state), []);

// Only the unseen app is returned on a later run, with singular wording.
out = runCode([sheets, slack], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.apps[0].title, 'Slack');
assert.equal(out[0].json.subject, 'Zapier app directory: 1 new integration');

// The Actor's empty-result marker and malformed rows are ignored.
assert.deepEqual(runCode([{ status: 'no_results' }], {}), []);
assert.deepEqual(runCode([], {}), []);
assert.deepEqual(runCode([{}, { title: '', url: 'https://zapier.com/apps/x/integrations' }], {}), []);

// A single JSON array item from the HTTP Request node is unwrapped and duplicates are removed.
out = runCode([[sheets, { ...sheets, url: 'https://www.zapier.com/apps/google-sheets/integrations/' }]], {});
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.apps[0].title, 'Google Sheets');

// Long descriptions are clipped in the digest only.
const longDescription = 'x'.repeat(300);
out = runCode([{ ...sheets, description: longDescription }], {});
assert.equal(out[0].json.apps[0].description.length, 300);
assert.ok(out[0].json.digest.includes('x'.repeat(240)));
assert.ok(!out[0].json.digest.includes('x'.repeat(241)));

// Seen keys older than 30 days are pruned and may alert again.
const oldState = { zapierDirectorySeen: { 'zapier:zapier.com/apps/google-sheets/integrations': Date.now() - 40 * 24 * 60 * 60 * 1000, stale: Date.now() - 40 * 24 * 60 * 60 * 1000 } };
out = runCode([sheets], oldState);
assert.equal(out[0].json.count, 1);
assert.ok(!('stale' in oldState.zapierDirectorySeen));
assert.ok(oldState.zapierDirectorySeen['zapier:zapier.com/apps/google-sheets/integrations'] > Date.now() - 60 * 1000);

// Custom dedupeDays: a key seen 10 days ago alerts again when dedupeDays is 7.
const weekState = { zapierDirectorySeen: { 'zapier:zapier.com/apps/google-sheets/integrations': Date.now() - 10 * 24 * 60 * 60 * 1000 } };
out = runCode([sheets], weekState, { ...settings, dedupeDays: 7 });
assert.equal(out[0].json.count, 1);

// A key seen 10 days ago stays suppressed with the default 30-day window.
const keptState = { zapierDirectorySeen: { 'zapier:zapier.com/apps/google-sheets/integrations': Date.now() - 10 * 24 * 60 * 60 * 1000 } };
assert.deepEqual(runCode([sheets], keptState), []);

console.log('workflow code harness: all checks passed');
