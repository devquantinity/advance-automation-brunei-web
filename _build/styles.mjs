// Makes the style sheets the pages load: css/site.<hash>.css, one for each kind of page (pages built on the same
// template page - the data-wf-page of their <html> - share one).  Each is the template's style sheet followed by
// css/aab.css, without the rules those pages cannot use, and minified.  The two source files are not changed.
//     node styles.mjs <site folder> <list.json>         (called by perf.styles() at the end of a build)
// list.json: { groups: { <kind>: [page, ...] }, scripts: [...], sheets: [...] } - paths below the site folder.
//
// A rule stays when every class, id, tag and attribute in its selector occurs somewhere in the pages of that kind or
// in the scripts they load (PurgeCSS).  The template's component classes (w-..., set and removed by its scripts
// while a page is used: open menus, current links, form states) always stay.  Custom properties, @font-face and
// @keyframes are never removed.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { PurgeCSS } from "purgecss";
import { minify } from "csso";

const [root, listFile] = process.argv.slice(2);
const { groups, scripts, sheets } = JSON.parse(fs.readFileSync(listFile, "utf8"));
const read = (f) => fs.readFileSync(path.join(root, f), "utf8");
// What counts as "occurs": every word, and - for selectors such as a[href^="tel:"] - every attribute value as written.
const words = (text) => {
    const found = text.match(/[A-Za-z0-9_-]+/g) || [];
    for (const m of text.matchAll(/=\s*"([^"]*)"/g)) found.push(m[1], ...m[1].split(/\s+/));
    return found;
};
// The site's own pictures and fonts keep their names when their content changes: they are asked for with
// ?v=<first 8 hex digits of the file's SHA-1>, exactly as the pages do (core.fingerprint), so that a preload in a page
// and the url() here are the same address and browsers can keep the file for good.
const fingerprints = (css) =>
    css.replace(/url\((["']?)(\.\.\/(?:images\/aab\/|fonts\/)[^"')?]+)\1\)/g, (all, quote, ref) => {
        const file = path.join(root, "css", ref);
        if (!fs.existsSync(file)) return all;
        return `url(${quote}${ref}?v=${crypto.createHash("sha1").update(fs.readFileSync(file)).digest("hex").slice(0, 8)}${quote})`;
    });
const sources = sheets.map((f) => ({ raw: read(f), name: f }));
const code = scripts.map((f) => ({ raw: read(f), extension: "js" }));

const files = {};
const sizes = {};
for (const [kind, pages] of Object.entries(groups)) {
    const purged = await new PurgeCSS().purge({
        content: [...pages.map((f) => ({ raw: read(f), extension: "html" })), ...code],
        css: sources,
        defaultExtractor: words,
        safelist: { standard: [/^w-/, /^wf-/] },
        keyframes: false,
        fontFace: false,
        variables: false,
    });
    const css = fingerprints(purged.map((p) => minify(p.css, { restructure: false, comments: false }).css).join("\n"));
    files[kind] = `css/site.${crypto.createHash("sha256").update(css).digest("hex").slice(0, 16)}.css`;
    sizes[files[kind]] = Buffer.byteLength(css);
    fs.writeFileSync(path.join(root, files[kind]), css);
}
for (const old of fs.readdirSync(path.join(root, "css"))) {
    if (/^site\.[0-9a-f]{16}\.css$/.test(old) && !(`css/${old}` in sizes)) fs.unlinkSync(path.join(root, "css", old));
}
console.log(JSON.stringify({ files, sizes, before: sources.reduce((n, s) => n + Buffer.byteLength(s.raw), 0) }));
