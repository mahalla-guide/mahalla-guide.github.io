import pathlib
root=pathlib.Path(__file__).resolve().parents[1]
html=(root/"admin/index.html").read_text(); js=(root/"admin/admin.js").read_text()
for token in ["blog-status-filter","suggestion-status-filter","blog-search","suggestion-search","blog-sort","suggestion-sort","blog-delete-sel","suggestion-delete-sel","مسح الفلاتر","تحديد الظاهر","تم النشر","مسودة","مخفي","مرفوض","بانتظار المراجعة"]:
    assert token in html, token
for token in ["renderBlogList","renderSuggestionList","blogStatusFilter","suggestionStatusFilter","blogFilterCounts","blogBulk","suggestionBulk","deleteSuggestion","blogMatches","blogSortItems"]:
    assert token in js, token
print("blog status filter ok")
assert "admin.js?v=20261230-2" in html and "admin.css?v=20261230-2" in html
