# Manual testing guide

A step-by-step check of every feature at https://cg-test.thesarwar.me (`demo` / `demo12345`), or
locally. All test files are in [`eval/dataset/files/`](../eval/dataset/files); each one is built to
exercise one behaviour, and its ground truth is in
[`eval/dataset/labels.json`](../eval/dataset/labels.json).

## 1. Upload several file types (Upload page)

Drag in `digital_01.pdf`, `multi_invoice_1.pdf`, `scanned_good.pdf`, `photo_good.png`,
`fax_batch.tiff`, `ap_export.xlsx`, `legacy_register.xls` and `vendor_lines.csv` together.

**Expect:** a progress bar per file. Each file moves through Uploading → Parsing / OCR → AI
extraction → Completed or Needs review. Spreadsheets finish in under a second; PDFs and images
take about 5–20 s.

## 2. Corrupted files

Drop `random_bytes.pdf`, `empty.csv`, `broken.xlsx` and `truncated.pdf`.

**Expect:** the first three are rejected straight away with a clear reason. `truncated.pdf` is
accepted, then shows **Failed** ("damaged or not a valid PDF"). An unsupported file such as a
`.docx` or `.zip` is refused before it is uploaded.

## 3. Documents list

Filter by status and file type, and search by file name.

**Expect:** columns for pages, OCR pages, invoice count, open issues and processing time. Rows that
are still processing update by themselves.

## 4. Document detail: extraction next to the source

* **`multi_invoice_1.pdf`:** 3 invoice tabs. Clicking a tab moves the source viewer to that
  invoice's page.
* **`scanned_good.pdf`:** the source viewer shows an **OCR** badge with a confidence percentage
  and the text Tesseract read.
* **`ap_export.xlsx`:** the source viewer shows the sheet tables (2 sheets). There are 9 invoices
  and the method is **Column mapping**, with no AI call.
* Every field has a confidence badge, and **Processing history** lists each stage with its timing.

## 5. Validation, correction and review

1. Upload `bad_total.pdf`, `bad_line_math.pdf` and `missing_fields.pdf`. All three end as
   **Needs review**:
   * `bad_total.pdf`: subtotal + tax ≠ total (the total is 50.00 too high).
   * `bad_line_math.pdf`: qty × price ≠ amount on line 1.
   * `missing_fields.pdf`: the invoice number and date are missing and show "not found". They must
     not be invented.
2. Open `bad_total.pdf` and click **Correct**. Set Total to subtotal + tax, enter a reason, then
   **Save & re-validate**.
   **Expect:** the issue disappears, the field gets an "edited" badge, and an entry appears under
   **Correction history**.
3. Click **Approve**, then open the **Review queue**.
   **Expect:** that invoice is gone and the other two are still listed. Approve one from the queue
   with the ✓ button.

## 6. Duplicates

Upload `digital_01_copy.pdf`, which has the same bytes as `digital_01.pdf`.

**Expect:** a **Duplicate file** badge in the list and a `duplicate_file` issue on the detail page.

## 7. Reprocessing

On any document, click **Reprocess**.

**Expect:** it goes through the stages again and the history shows a reprocess event. **Retry
failed** on the Documents page requeues failed files; `truncated.pdf` fails again, which is the
correct result.

## 8. Search

| Mode | Query | Expect |
|---|---|---|
| Keyword | an invoice number copied from a document | that invoice, plus highlighted page snippets |
| Keyword | `"consulting hours"` (with the quotes) | pages containing that exact phrase |
| Semantic | `cloud server bills` | invoices with hosting or database lines, even without those words |
| Hybrid | anything | both kinds of result, fused |

Open **Filters** and try currency `EUR` or a minimum total. Results narrow down in every mode.

## 9. Cross-verification

1. Compare `digital_01.pdf` with `digital_01_copy.pdf`. **Expect:** Matched.
2. Correct the total on one of them (as in step 5) and compare again. **Expect:** Differences,
   with the total listed as source vs target.

## 10. Session and security

* Sign out, then open `/documents` directly. **Expect:** you are sent to the login page, and after
  signing in you return to `/documents`.
* Open https://cg-test.api.thesarwar.me/api/v1/documents/ without a token. **Expect:** 401.

## Good to know

* `scanned_poor.pdf` and `receipt_poor.jpg` are deliberately bad scans. Expect low OCR confidence,
  some empty fields and review flags. Leaving a field empty rather than guessing is the intended
  behaviour.
* Each PDF or image costs one Claude call. Spreadsheets cost nothing.
