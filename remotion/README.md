# GuideForge motion engine (Part 7)

Use Node 20+ (the current Node 20 LTS patch is recommended). Install the exact locked dependencies with `npm ci`; all Remotion packages are pinned to 4.0.549. The lockfile is source-controlled input and must travel with package.json between macOS and Windows.

```sh
npm ci
node node_modules/@remotion/cli/remotion-cli.js browser ensure
npm test
npm run typecheck
npm run check-vocab
node node_modules/@remotion/cli/remotion-cli.js studio src/index.ts
```

Studio opens the built-in sample without a job. Real rendering uses the Python manifest and a copied public directory. All animation derives from composition frames; TextSlot3D now renders extruded scene stacks, and the global caption layer renders pop3d/flat/off captions. Part 9 adds audio mixing. See docs/MOTION.md for the camera/plane contract, vocabulary registry, transitions and extension recipe.

Remotion is free for individuals and companies of up to 3 people, subject to its terms: [license and pricing](https://www.remotion.dev/docs/license/pricing). Re-check eligibility if the owner's team grows or when Remotion 5 changes the license. This project deliberately stays on Remotion 4.x.
