from pathlib import Path
def test_doc_records_boundaries():
 t=Path('docs/analysis/2026-12-06-trust-report-extension-and-t7-precheck.md').read_text()
 for s in ['11/11','4a1ab7f39ea0e8632dc61d8da00d24af6eb6296dca34f6be2d1b8654355fbd50','46467304928','not lane correctness','must not count as first observation']:assert s in t
