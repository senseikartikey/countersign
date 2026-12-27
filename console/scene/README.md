# The room

The 3D room of the public site. `room.js` is the scene, `page.js` the light and the camera, `render.mjs` writes the pictures to `console/public/room` and the
places of the labels to `console/data/room.json`. The site itself does not need any of this to build.

```
npm install
node render.mjs --fast --out /tmp/room    # drafts, about a minute
node render.mjs                           # everything, about 15 minutes on an M5 Pro
node render.mjs verifier only-verifier    # only some pictures
```

It needs a GPU with WebGPU and Playwright's Chromium (`npx playwright-core install chromium`), or another Chromium named in `BROWSER_PATH`.
Built with three.js, three-gpu-pathtracer and three-mesh-bvh (all MIT).
