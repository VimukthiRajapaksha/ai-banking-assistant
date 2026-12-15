import type { Upload } from '../types';

/** The lending MCP server reads at most this many bytes of a paper, so a larger one could never be checked. */
export const MAX_FILE_BYTES = 5_000_000;
/** All papers in one request: base64 adds a third and the API's body limit is 15 MB. */
export const MAX_TOTAL_BYTES = 10_000_000;

export interface FileLike { name: string; type: string; size: number }

/** Why a set of files cannot be sent, in plain words, or null when they can. PDFs only in this version. */
export function checkFiles(files: readonly FileLike[], alreadyChosen = 0): string | null {
  let total = 0;
  for (const file of files) {
    const isPdf = file.type === 'application/pdf' || (file.type === '' && /\.pdf$/i.test(file.name));
    if (!isPdf) return `"${file.name}" is not a PDF. Please upload PDF files.`;
    if (file.size === 0) return `"${file.name}" is empty.`;
    if (file.size > MAX_FILE_BYTES) return `"${file.name}" is larger than ${MAX_FILE_BYTES / 1_000_000} MB.`;
    total += file.size;
  }
  void alreadyChosen;
  if (total > MAX_TOTAL_BYTES) return `Together the files are larger than ${MAX_TOTAL_BYTES / 1_000_000} MB.`;
  return null;
}

/** The file's bytes. FileReader rather than `file.arrayBuffer()`, which older browsers and the test DOM lack. */
function readBytes(file: Blob): Promise<ArrayBuffer> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as ArrayBuffer);
    reader.onerror = () => reject(new Error('The file could not be read.'));
    reader.readAsArrayBuffer(file);
  });
}

/** Read a file as a base64 upload, after checking its first bytes really are a PDF. */
export async function toUpload(file: File): Promise<Upload> {
  const bytes = new Uint8Array(await readBytes(file));
  if (String.fromCharCode(...bytes.slice(0, 5)) !== '%PDF-') throw new Error(`"${file.name}" does not look like a PDF.`);
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  return { name: file.name, contentType: 'application/pdf', content: btoa(binary) };
}
