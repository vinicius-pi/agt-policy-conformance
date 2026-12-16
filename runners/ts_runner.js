'use strict';

// Load the built entry points from the pinned checkout, never a global npm package.
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(process.argv[2], 'agent-governance-typescript', 'dist');
const { PolicyEngine } = require(path.join(root, 'policy.js'));
const { ConflictResolutionStrategy } = require(path.join(root, 'types.js'));
const strategies = new Set(Object.values(ConflictResolutionStrategy));

const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const results = cases.map(({ id, strategy, request, policies }) => {
  if (!strategies.has(strategy)) throw new Error(`Unknown strategy for ${id}`);
  const engine = new PolicyEngine(undefined, strategy);
  for (const yaml of policies) engine.loadYaml(yaml);
  const result = engine.evaluatePolicy('did:agentmesh:sample', { action: { type: request } });
  return {
    id,
    action: result.action,
    allowed: result.allowed,
    matched_rule: result.matchedRule ?? null,
  };
});
process.stdout.write(JSON.stringify(results));
