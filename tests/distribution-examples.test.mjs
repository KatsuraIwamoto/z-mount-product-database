/** @file Run both editions of the JavaScript reader against local Full distributions. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { mock, test } from "node:test";
import { runInNewContext } from "node:vm";

for (const language of ["ja", "en"]) {
  const guide = new URL(`../docs/${language}/use-data.md`, import.meta.url);
  const section = readFileSync(guide, "utf8").split("{#read-data}")[1].split("\n## ")[0];
  const reader = section.split("```javascript\n")[1].split("```")[0];

  for (const [dataset, array] of [["lenses", "products"], ["adapters", "adapters"]]) {
    const filename = `z-mount-${dataset}.full.json`;
    const raw = readFileSync(new URL(`../dist/${filename}`, import.meta.url), "utf8");
    for (const distinctIds of [false, true]) {
      const scenario = distinctIds ? "distinct manufacturer and brand IDs" : "the published data";
      /**
       * Check that each ID resolves to the correct manufacturer or brand name.
       *
       * @returns {Promise<void>} Resolves after comparing the printed product with the
       *   input. Rejects on script, JSON, request, or output errors.
       */
      test(`${language} JavaScript reads ${dataset} with ${scenario}`, async () => {
        const data = JSON.parse(raw);
        const first = data[array][0];
        let input = raw;
        if (distinctIds) {
          // Shared IDs on the first record would hide a lookup in the wrong registry.
          first.identity.manufacturerId = "example-maker";
          first.identity.brandId = "example-brand";
          data.referenceData.manufacturers = { "example-maker": { name: "Example Manufacturer" } };
          data.referenceData.brands = { "example-brand": { name: "Example Brand" } };
          data[array] = [first];
          data.recordCount = 1;
          input = JSON.stringify(data);
        }
        // Resolve the browser request with the local input, without a network connection.
        const fetch = mock.fn(() => Promise.resolve(new Response(input)));
        const log = mock.fn();
        const code = reader.replace("z-mount-lenses.full.json", filename);
        // The async wrapper supports the module's top-level await and propagates reader failures.
        await runInNewContext(`(async () => {\n${code}\n})()`, { fetch, console: { log } });
        assert.equal(fetch.mock.callCount(), 1);
        assert.equal(fetch.mock.calls[0].arguments[0], `/data/${filename}`);
        assert.equal(log.mock.callCount(), 1);
        const output = JSON.parse(log.mock.calls[0].arguments[0]);

        const { manufacturerId, brandId, productName } = first.identity;
        const expected = {
          id: first.id,
          identity: {
            manufacturerId,
            manufacturerName: data.referenceData.manufacturers[manufacturerId].name,
            brandId,
            brandName: data.referenceData.brands[brandId].name,
            productName,
          },
        };
        if (dataset === "lenses") {
          expected.productType = first.productType;
          if (!distinctIds) {
            assert.deepEqual(output, JSON.parse(section.split("```json\n")[1].split("```")[0]));
          }
        }
        assert.deepEqual(output, {
          dataVersion: data.dataVersion,
          recordCount: data[array].length,
          firstProduct: expected,
        });
      });
    }
  }
}
