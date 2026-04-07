import * as esbuild from "esbuild";

const isWatch = process.argv.includes("--watch");

const shared = {
  bundle: true,
  sourcemap: isWatch ? "inline" : false,
  minify: !isWatch,
};

const contentBuild = {
  ...shared,
  entryPoints: ["src/content/index.js"],
  outfile: "dist/content.js",
  format: "iife",
};

const backgroundBuild = {
  ...shared,
  entryPoints: ["src/background/index.js"],
  outfile: "dist/background.js",
  format: "esm",
};

if (isWatch) {
  const ctx1 = await esbuild.context(contentBuild);
  const ctx2 = await esbuild.context(backgroundBuild);
  await ctx1.watch();
  await ctx2.watch();
  console.log("Watching for changes...");
} else {
  await esbuild.build(contentBuild);
  await esbuild.build(backgroundBuild);
  console.log("Build complete.");
}
