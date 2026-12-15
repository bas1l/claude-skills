"""Open each docx in a SEPARATE, HIDDEN Word instance; report whether Word opens it, and optionally
compare Word's own accept-all and reject-all text with the engine's.

    python word_open_check.py [--compare] layer1.docx layer2.docx ...

Windows with Word and pywin32 only. Uses DispatchEx (a new Word process, never the user's running
Word), Visible False, DisplayAlerts 0, works on a scratch copy in a temporary folder, and quits only
the instance it started. Nothing appears on screen. A schema validator is not enough: Word refuses
some files a validator accepts (w:delText inside w:moveFrom is one).
"""
import os, re, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def _norm(s):
    return re.sub(r'[\W_]+', '', s or '', flags=re.U).lower()


def engine_text(path, accept):
    import chainlib as L
    p = L.Pkg(path)
    L.resolve(p.body, lambda e: accept)
    txt = '\n'.join(L.unit_text(e, p) for e in L.body_units(p.body))
    return _norm(''.join(ch for ch in txt if not L.is_private(ch)))


def _open(w, path):
    # FileName, ConfirmConversions, ReadOnly, AddToRecentFiles, PasswordDocument, PasswordTemplate, Revert,
    # WritePasswordDocument, WritePasswordTemplate, Format, Encoding, Visible, OpenAndRepair,
    # DocumentDirection, NoEncodingDialog. The document gets a window (accept-all and reject-all need
    # one) inside the instance, which itself stays invisible (Application.Visible False).
    return w.Documents.Open(os.path.abspath(path), False, False, False, '', '', False, '', '', 0, 0, True, False, 0, True)


def check(paths, compare=False):
    import pythoncom, win32com.client
    pythoncom.CoInitialize()
    w = win32com.client.DispatchEx('Word.Application')
    res = {}
    tmpdir = tempfile.mkdtemp(prefix='wordcheck_')
    try:
        w.Visible = False
        w.DisplayAlerts = 0
        try:
            w.Options.ConfirmConversions = False
        except Exception:
            pass
        for k, p in enumerate(paths):
            tmp = os.path.join(tmpdir, 'c%d.docx' % k)
            shutil.copyfile(p, tmp)
            line = {}
            try:
                d = _open(w, tmp)
                line['opened'] = True
                line['paragraphs'] = d.Paragraphs.Count
                line['revisions'] = d.Revisions.Count
                line['comments'] = d.Comments.Count
                if compare:
                    d.Content.Revisions.AcceptAll()
                    line['word_accept_equals_engine'] = _norm(d.Content.Text) == engine_text(p, True)
                    d.Close(0)
                    d = _open(w, tmp)
                    d.Content.Revisions.RejectAll()
                    line['word_reject_equals_engine'] = _norm(d.Content.Text) == engine_text(p, False)
                d.Close(0)
            except Exception as e:
                line.setdefault('opened', False)
                line['error'] = str(e)[:300]
            res[p] = line
        return res
    finally:
        try:
            w.Quit(0)
        except Exception:
            pass
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--compare']
    for k, v in check(args, compare='--compare' in sys.argv).items():
        print(os.path.basename(k), '->', v)
