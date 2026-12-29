import pathlib
root=pathlib.Path(__file__).resolve().parents[1]
html=(root/"admin/index.html").read_text(); js=(root/"admin/admin.js").read_text()
for token in ["blog-status-filter","suggestion-status-filter","تم النشر","مسودة","مخفي","مرفوض","بانتظار المراجعة"]:
    assert token in html, token
for token in ["renderBlogList","renderSuggestionList","blogStatusFilter","suggestionStatusFilter","blogFilterCounts"]:
    assert token in js, token
print("blog status filter ok")
