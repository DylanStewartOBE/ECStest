// Dump a DWG file to JSON (entities, tables, blocks) with LibreDWG compiled to WebAssembly.
// Usage: node dwg_to_json.mjs <input.dwg> <output.json>
import { Dwg_File_Type, LibreDwg } from '@mlightcad/libredwg-web';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const libredwg = await LibreDwg.create(path.join(here, 'node_modules/@mlightcad/libredwg-web/wasm/'));
const dwg = libredwg.dwg_read_data(fs.readFileSync(process.argv[2]), Dwg_File_Type.DWG);
const db = libredwg.convert(dwg);
fs.writeFileSync(
  process.argv[3],
  JSON.stringify(db, (k, v) => (v instanceof Uint8Array ? undefined : typeof v === 'bigint' ? Number(v) : v)),
);
console.log(`${db.entities.length} entities, ${db.tables.BLOCK_RECORD.entries.length} blocks -> ${process.argv[3]}`);
