# -*- coding: utf-8 -*-
"""SEO items 8+12 (2027-01-02): unique sector introductions and
sector x area pages, generated from the actual records at build time.

Every number in the generated text is computed from records.json in this
module, so counts stay current on every rebuild; nothing numeric is
hardcoded. The hand-written guide paragraphs carry no numbers and no
claims about the local market beyond what the records themselves show.
No source talk and no «الأول/الأكبر» claims on these public pages.
"""
import html
from collections import Counter

e = html.escape

MIN_AREA_RECORDS = 8  # item 12: no sector x area page below this count

DISTRICT_SHORT = {"n001": "حي أول", "n002": "حي ثانٍ"}

# Short search-style label per sector, used in headings, FAQ and the
# sector x area titles (e.g. «المطاعم والأغذية في حي ثانٍ»).
SHORT = {
    "trade-shopping": "محلات التجارة والتسوق",
    "food-restaurants": "المطاعم والأغذية",
    "health-medical": "الخدمات الصحية والطبية",
    "education": "الخدمات التعليمية",
    "professional-services": "الخدمات المهنية",
    "maintenance-crafts": "خدمات الصيانة والحرف",
    "automotive-transport": "خدمات السيارات والمواصلات",
    "financial-services": "الخدمات المالية",
    "public-services": "الخدمات العامة",
    "events-entertainment": "خدمات المناسبات والترفيه",
    "textiles-fabrics": "محلات الأقمشة والمنسوجات",
    "agriculture-livestock": "خدمات الزراعة والثروة الحيوانية",
    "industry-factories": "المصانع",
}

# Hand-written, number-free guide text per sector: what the sector covers
# for a visitor in El Mahalla El Kubra and its villages, and how to choose
# from the listing. Two paragraphs each; wording is unique per sector.
GUIDE = {
    "trade-shopping": (
        "يجمع قسم التجارة والتسوق محلات البيع بالتجزئة التي يتعامل معها أهل المدينة والقرى في مشترياتهم اليومية والموسمية، من الملابس والأحذية والمفروشات إلى الأدوات المنزلية والإلكترونيات والبقالة والسوبر ماركت. ولأن أسماء كثيرة تتشابه في هذا القسم، يساعدك عمود التصنيف في القائمة أسفل الصفحة على التمييز بين محل ملابس ومحل أدوات منزلية أو إلكترونيات قبل فتح صفحة أي نشاط.",
        "عند المقارنة بين محلات التسوق، افتح صفحة النشاط وراجع العنوان والمنطقة ووسائل التواصل المنشورة، ثم اتصل أو راسل الصفحة قبل الذهاب للتأكد من توفر الصنف الذي تبحث عنه ومقاسه أو موديله، لأن الدليل لا يعرض أسعاراً ولا مخزوناً. وإذا كنت تشتري لبيت جديد أو تجهز مناسبة، جرّب البحث باسم الشارع أو المنطقة داخل صفحة التصفح والفلترة لتضييق النتائج حول مكان سكنك بدل تصفح القائمة كاملة.",
    ),
    "food-restaurants": (
        "يضم قسم المطاعم والأغذية المطاعم والمطاعم الشعبية ومحلات الوجبات السريعة والكافيهات والمخابز ومحلات الحلويات المسجلة في مدينة المحلة الكبرى وقرى المركز. يبحث الزائر هنا عادة عن مكان قريب من بيته أو عمله لوجبة سريعة أو قهوة أو طلب للبيت، ولذلك رُتبت القائمة أسفل الصفحة مع بيان تصنيف كل نشاط ومنطقته حتى تفرّق بسرعة بين مطعم وكافيه ومخبز.",
        "قبل اختيار مطعم أو كافيه، راجع في صفحة النشاط العنوان ورقم الهاتف المنشور وصفحة التواصل إن وجدت، واتصل للتأكد من مواعيد العمل وخدمة التوصيل ونطاقها، فالدليل لا ينشر قوائم طعام ولا أسعاراً ولا تقييمات. وإذا أردت مكاناً في حي بعينه أو قرية بعينها، استخدم صفحات القطاع بحسب المنطقة المرتبطة أسفل هذه الصفحة، أو ابحث بالاسم في صفحة التصفح والفلترة مع اختيار التصنيف.",
    ),
    "health-medical": (
        "يجمع قسم الصحة والطب العيادات والأطباء والمستشفيات ومراكز الأسنان ومعامل التحاليل ومراكز الأشعة والصيدليات ومراكز العلاج الطبيعي المسجلة في المحلة الكبرى ومركزها. كثير من الزوار يصلون إلى هذا القسم وهم يبحثون عن تخصص بعينه أو عن صيدلية أو معمل قريب، ولذلك يوضح عمود التصنيف في القائمة نوع كل نشاط، وتوضح صفحة النشاط تخصصه إن كان مسجلاً وعنوانه ووسائل التواصل المنشورة.",
        "عند اختيار عيادة أو معمل أو صيدلية، تأكد بالاتصال قبل الذهاب من مواعيد الحضور والحجز وهل الخدمة التي تحتاجها متاحة في ذلك اليوم، لأن مواعيد العمل غير مسجلة إلا في جزء من سجلات هذا القسم. وفي الحالات الطارئة لا تعتمد على ترتيب القائمة، بل اتصل مباشرة بأقرب مستشفى أو خدمة إسعاف، ثم استخدم الدليل بعدها للوصول إلى العيادات والصيدليات والمعامل القريبة من منطقتك.",
    ),
    "education": (
        "يضم قسم التعليم المدارس الحكومية والخاصة والمعاهد والحضانات ومراكز الدروس والتدريب والمكتبات والأنشطة التعليمية المسجلة في مدينة المحلة الكبرى وقرى المركز. يبحث أولياء الأمور هنا عن مدرسة أو حضانة قريبة من السكن، ويبحث الطلاب عن معهد أو مركز دروس أو مكتبة، ولذلك يبين تصنيف كل سجل في القائمة نوع الجهة التعليمية ومنطقتها حتى لا تختلط حضانة بمدرسة أو مكتبة بمركز تدريب.",
        "قبل التقديم لأي مدرسة أو حضانة أو معهد، راجع صفحة النشاط للوصول إلى العنوان ووسائل التواصل المنشورة، ثم اسأل الجهة نفسها عن مواعيد التقديم والأوراق المطلوبة والمصروفات، فالدليل لا ينشر مصروفات ولا نتائج قبول. وإذا كنت تقارن بين خيارات في قرية أو حي بعينه، ابدأ من صفحة القرية أو الحي لترى الأنشطة التعليمية المسجلة فيها، ثم عد إلى هذه القائمة للمقارنة الأوسع.",
    ),
    "professional-services": (
        "يجمع قسم الخدمات المهنية المحامين والمحاسبين والمهندسين والمكاتب الاستشارية ومكاتب الخدمات الحكومية ومراكز الطباعة والترجمة وخدمات الكمبيوتر المسجلة في المحلة الكبرى ومركزها. يحتاج الزائر هذا القسم غالباً عند إنهاء معاملة أو تأسيس نشاط أو تجهيز أوراق، ولذلك يهمه أن يعرف تخصص المكتب ومنطقته ووسيلة التواصل معه قبل الذهاب، وهو ما توضحه القائمة وصفحة كل نشاط.",
        "عند اختيار محامٍ أو محاسب أو مكتب خدمات، اتصل أولاً واشرح نوع المعاملة واسأل عن الأوراق المطلوبة وموعد الحضور، ولا ترسل مستندات حساسة إلا بعد التأكد من هوية المكتب وعنوانه. وإذا لم تجد التخصص الدقيق في تصنيفات القائمة، ابحث في صفحة التصفح والفلترة بكلمة من اسم المهنة أو الخدمة، لأن جزءاً من سجلات الخدمات المهنية مسجل دون تصنيف فرعي حتى الآن.",
    ),
    "maintenance-crafts": (
        "يضم قسم الصيانة والحرف السباكين والكهربائيين والنجارين والحدادين وفنيي صيانة الأجهزة والتكييف والدهانات وأعمال المقاولات والتشطيبات وصيانة السيارات المسجلين في مدينة المحلة الكبرى وقراها. يصل الزائر إلى هنا عادة عند عطل مفاجئ في البيت أو عند تجهيز شقة، فيحتاج فنياً قريباً يمكن الوصول إليه بسرعة، ولذلك توضح القائمة تصنيف كل نشاط ومنطقته، وتوضح صفحة النشاط وسائل التواصل المنشورة.",
        "قبل الاتفاق مع أي فني صيانة أو حرفي، صِف العطل أو الشغل المطلوب بدقة واسأل عن تكلفة المعاينة وقطع الغيار والضمان على الشغل، واتفق على ذلك قبل بدء العمل، فالدليل لا ينشر أسعاراً ولا تقييمات للفنيين. وإذا كان العطل في سيارة، انتبه إلى أن صيانة السيارات تظهر هنا وفي قسم السيارات والمواصلات معاً، فجرّب القسمين عند البحث عن مركز صيانة قريب منك.",
    ),
    "automotive-transport": (
        "يجمع قسم السيارات والمواصلات معارض السيارات ومراكز الصيانة ومحلات قطع الغيار والإطارات ومغاسل السيارات وخدمات النقل والتوصيل والمواقف المسجلة في المحلة الكبرى ومركزها. يبحث الزائر هنا عن قطعة غيار أو مركز صيانة أو وسيلة نقل، وتختلف هذه الاحتياجات كثيراً، ولذلك يبين تصنيف كل سجل في القائمة نوع الخدمة حتى لا تصل إلى معرض سيارات وأنت تبحث عن مغسلة أو محل إطارات.",
        "عند شراء قطعة غيار أو الاتفاق على صيانة، اتصل بالمحل أو المركز أولاً واذكر نوع السيارة وموديلها وسنة صنعها للتأكد من توفر القطعة المناسبة، واسأل عن الضمان وإمكانية الاستبدال قبل الدفع. وإذا كنت تبحث عن خدمة نقل أو توصيل من قرية إلى المدينة أو العكس، راجع صفحة النشاط لمعرفة منطقة الخدمة ووسيلة الحجز المنشورة، ثم أكّد الموعد والسعر مع مقدم الخدمة مباشرة.",
    ),
    "financial-services": (
        "يضم قسم الخدمات المالية البنوك ومكاتب الصرافة وماكينات الصراف الآلي وشركات التأمين والخدمات المحاسبية وخدمات الدفع والتحويل المسجلة في مدينة المحلة الكبرى ومركزها. عدد السجلات المنشورة في هذا القسم ما زال محدوداً مقارنة ببقية أقسام الدليل، ولذلك قد تجد فرع بنك أو خدمة تحويل تعمل في المدينة أو إحدى القرى ولم تُسجل هنا بعد، وغيابها من القائمة لا يعني أنها غير موجودة على أرض الواقع.",
        "قبل الذهاب إلى فرع بنك أو مكتب صرافة أو خدمة تحويل، تأكد من العنوان ومواعيد العمل بالاتصال أو من صفحة النشاط إن توفرت وسيلة تواصل منشورة، واحمل بطاقة الرقم القومي لأن أغلب المعاملات المالية تشترطها. ولا تشارك بيانات حسابك أو أرقامك السرية مع أي جهة تتواصل معك مدعية أنها بنك أو شركة تحويل، فالدليل يعرض بيانات التواصل المنشورة فقط ولا يطلب منك أي بيانات مالية.",
    ),
    "public-services": (
        "يجمع قسم الخدمات العامة المصالح الحكومية ومكاتب البريد ومراكز الشباب والجمعيات الأهلية ودور العبادة والمكتبات العامة ومراكز الخدمات المجتمعية المسجلة في مدينة المحلة الكبرى وقرى المركز. هذا القسم هو ما يبحث عنه الزائر عند إنهاء معاملة رسمية أو الوصول إلى مكتب بريد أو مركز شباب أو جمعية في قريته، ولذلك يبين تصنيف كل سجل نوع الجهة، وتبين صفحته عنوانها ووسائل التواصل المنشورة إن وجدت.",
        "عند إنهاء معاملة في مصلحة حكومية أو مكتب بريد، راجع صفحة النشاط لمعرفة العنوان، ثم تأكد من مواعيد العمل والأوراق المطلوبة قبل الذهاب حتى لا تضيع رحلتك، لأن المواعيد غير مسجلة إلا في عدد قليل من سجلات هذا القسم. وإذا كنت تبحث عن خدمة داخل قريتك تحديداً، ابدأ من صفحة القرية لترى ما هو مسجل فيها من خدمات عامة، ثم وسّع البحث إلى قرى الوحدة المحلية نفسها عند الحاجة.",
    ),
    "events-entertainment": (
        "يضم قسم المناسبات والترفيه قاعات الأفراح والاستراحات والحدائق والأندية والملاعب وأماكن الترفيه والمصورين ومنظمي المناسبات المسجلين في المحلة الكبرى ومركزها. يبحث الزائر هنا عند تجهيز فرح أو خطوبة أو عيد ميلاد، أو عند البحث عن نادٍ أو ملعب أو مكان للخروج مع الأسرة، ولذلك يفرّق تصنيف كل سجل في القائمة بين قاعة مناسبات ونادٍ رياضي ومصور ومنظم حفلات حتى تصل إلى ما تريده مباشرة.",
        "عند حجز قاعة أفراح أو مصور أو منظم مناسبات، اتصل قبل الذهاب واسأل عن الأيام المتاحة والسعة والخدمات المشمولة والسعر الإجمالي، ودوّن الاتفاق كتابة قبل دفع أي مقدم، فالدليل لا ينشر أسعاراً ولا مواعيد حجز. وإذا كنت تقارن بين أماكن في المدينة وأماكن في القرى، راجع منطقة كل نشاط في القائمة وصفحة النشاط، لأن قرب المكان من أهل المناسبة وضيوفهم عامل عملي في الاختيار.",
    ),
    "textiles-fabrics": (
        "يختص قسم الغزل والنسيج والمنسوجات هنا بمحلات الأقمشة والتفصيل والخياطة والمفروشات والملابس الجاهزة بالجملة، وهو مختلف عن قسم مصانع المحلة الكبرى الذي يجمع المصانع نفسها. عدد السجلات المنشورة في هذا القسم ما زال صغيراً جداً، فإذا كنت تبحث عن قماش أو ترزي أو مفروشات بالجملة ولم تجد ما تريده في القائمة، جرّب أيضاً قسم التجارة والتسوق وقسم المصانع، فقد يكون النشاط مسجلاً في أحدهما.",
        "عند شراء قماش أو الاتفاق على تفصيل، اسأل المحل أو الترزي عن نوع الخامة وعرض القماش وموعد التسليم وتكلفة التفصيل قبل القص، واحتفظ بعينة من القماش المتفق عليه إن أمكن. وإذا كان نشاطك محل أقمشة أو ورشة خياطة أو تجارة مفروشات بالجملة في المدينة أو إحدى القرى وغير مسجل هنا، يمكنك إضافته من صفحة أضف نشاطك ليظهر في هذا القسم بعد مراجعة إدارة الدليل واعتمادها.",
    ),
    "agriculture-livestock": (
        "يختص قسم الزراعة والثروة الحيوانية بمستلزمات الزراعة والأسمدة ومحلات الأعلاف ومعدات الري والعيادات البيطرية والأدوية البيطرية التي تخدم فلاحي مركز المحلة الكبرى وقراه. عدد السجلات المنشورة في هذا القسم ما زال صغيراً جداً مقارنة باحتياج القرى، فغياب محل أعلاف أو عيادة بيطرية من القائمة لا يعني عدم وجودها في قريتك أو القرى المجاورة، بل يعني أنها لم تُسجل في الدليل بعد.",
        "عند شراء أسمدة أو أعلاف أو أدوية بيطرية، تأكد من اسم المنتج وتركيزه وتاريخ صلاحيته، واسأل البائع أو الطبيب البيطري عن الجرعة وطريقة الاستخدام المناسبة لمحصولك أو حيواناتك قبل الشراء. وإذا كان نشاطك محل مستلزمات زراعية أو أعلاف أو عيادة بيطرية في إحدى قرى المركز، يمكنك إضافته من صفحة أضف نشاطك ليصل إليه أهل قريتك والقرى المجاورة بعد المراجعة والاعتماد.",
    ),
    "industry-factories": (
        "يجمع قسم مصانع المحلة الكبرى المصانع المسجلة في المدينة وقرى المركز، وفي مقدمتها مصانع الغزل والنسيج والملابس الجاهزة والمفروشات والوبريات والصباغة والطباعة والتجهيز، إلى جانب مصانع البلاستيك والتعبئة والتصنيع الغذائي والمعادن والأخشاب والأثاث. يبحث الزائر هنا عن مصنع لطلبية جملة أو توريد أو فرصة عمل أو تعاقد، ولذلك يبين تصنيف كل مصنع في القائمة مجال تصنيعه ومنطقته قبل فتح صفحته.",
        "عند التواصل مع أي مصنع لطلبية أو توريد، جهّز مواصفات المنتج والكمية وموعد التسليم المطلوب، واسأل عن الحد الأدنى للطلب وإمكانية المعاينة أو إرسال عينة قبل التعاقد، فالدليل لا ينشر أسعاراً ولا طاقات إنتاجية. وإذا كنت تبحث عن محلات أقمشة أو مفروشات بالجملة لا عن مصنع، راجع قسم الغزل والنسيج والمنسوجات وقسم التجارة والتسوق، فقد تجد فيهما ما يناسب احتياجك بصورة مباشرة.",
    ),
}


def area_key(r):
    """('district', id) / ('village', id) / ('city', None) for a record.

    Matches the district/village page definitions in build_pages.py:
    district pages list city records assigned to that district, village
    pages list records carrying that village_id."""
    loc = r["location"]
    if loc.get("village_id"):
        return ("village", loc["village_id"])
    if loc.get("area_type") == "city" and loc.get("district_id") in DISTRICT_SHORT:
        return ("district", loc["district_id"])
    return ("city", None)


def combos(records):
    """{(sector_slug, kind, area_id): [records]} with >= MIN_AREA_RECORDS."""
    grouped = {}
    for r in records:
        kind, aid = area_key(r)
        if kind == "city":
            continue
        grouped.setdefault((r["category_slug"], kind, aid), []).append(r)
    return {k: v for k, v in grouped.items() if len(v) >= MIN_AREA_RECORDS}


def _pct(part, whole):
    return round(100 * part / whole) if whole else 0


def _pct_text(part, whole):
    """Percent for prose; a tiny sector is «أقل من 1٪», never «0٪»."""
    if part and whole and 100 * part / whole < 0.5:
        return "أقل من 1"
    return str(_pct(part, whole))


def _contact_counts(recs):
    def n(field):
        return sum(1 for r in recs if (r.get("contact") or {}).get(field))
    return {
        "phone": n("phone"), "facebook": n("facebook"), "website": n("website"),
        "address": sum(1 for r in recs if r["location"].get("address_text")),
        "coords": sum(1 for r in recs if r["location"].get("coordinates")),
        "hours": sum(1 for r in recs if r.get("working_hours")),
    }


def _sub_counts(recs, subnames):
    subs = Counter(r["subcategory_slug"] for r in recs if r.get("subcategory_slug"))
    named = [(subnames.get(s, s), n) for s, n in subs.most_common()]
    unclassified = sum(1 for r in recs if not r.get("subcategory_slug"))
    return named, unclassified


def _join_counts(pairs):
    return "، ".join(f"{name} ({n})" for name, n in pairs)


def sector_faq(slug, sector_name, recs, total_records, villages_by_id, subnames):
    """Real questions answered from the records; wording carries the
    sector label so no sentence repeats across sector pages."""
    short = SHORT.get(slug, sector_name)
    n = len(recs)
    areas = Counter(area_key(r) for r in recs)
    d1, d2 = areas.get(("district", "n001"), 0), areas.get(("district", "n002"), 0)
    city_rest = areas.get(("city", None), 0)
    village_recs = sum(v for (k, _), v in areas.items() if k == "village")
    village_ids = {aid for (k, aid) in areas if k == "village"}
    cc = _contact_counts(recs)
    named, _un = _sub_counts(recs, subnames)
    top_sub = named[0] if named else None
    faq = []
    faq.append((
        f"كم عدد {short} المسجلة في المحلة الكبرى ومركزها؟",
        f"يضم الدليل حالياً {n} سجلاً في قسم {sector_name}، أي {_pct_text(n, total_records)}٪ من إجمالي "
        f"سجلاته البالغ {total_records} سجلاً، ويتحدث العدد كلما اعتُمد نشاط جديد في {short}.",
    ))
    if d1 or d2:
        bigger = "حي ثانٍ" if d2 >= d1 else "حي أول"
        faq.append((
            f"أين تتركز {short} داخل مدينة المحلة الكبرى؟",
            f"يوجد {d1} سجلاً من {short} في حي أول و{d2} سجلاً في حي ثانٍ، فيكون {bigger} الأعلى "
            f"عدداً بين الحيين في هذا القسم، و{city_rest} سجلاً داخل المدينة دون تحديد حي.",
        ))
    else:
        faq.append((
            f"أين توجد {short} المسجلة داخل مدينة المحلة الكبرى؟",
            f"سجلات {short} داخل المدينة وعددها {city_rest} سجلاً لم يُحدد حيها في البيانات المنشورة، "
            f"فتظهر بمنطقة مدينة المحلة الكبرى دون نسبة إلى حي أول أو حي ثانٍ.",
        ))
    if village_recs:
        top_village = max(
            ((aid, c) for (k, aid), c in areas.items() if k == "village"),
            key=lambda x: x[1])
        vname = villages_by_id.get(top_village[0], {}).get("name_ar", top_village[0])
        faq.append((
            f"هل توجد {short} مسجلة في قرى مركز المحلة الكبرى؟",
            f"نعم، يوجد {village_recs} سجلاً من {short} موزعة على {len(village_ids)} قرية، وأعلى قرية "
            f"عدداً في هذا القسم هي {vname} بعدد {top_village[1]} سجلاً.",
        ))
    else:
        faq.append((
            f"هل توجد {short} مسجلة في قرى مركز المحلة الكبرى؟",
            f"لا توجد حتى الآن سجلات من {short} منسوبة إلى قرية بعينها، فكل سجلات القسم البالغة {n} "
            f"سجلاً داخل مدينة المحلة الكبرى، ويمكن لصاحب نشاط في القرى إضافته بعد المراجعة والاعتماد.",
        ))
    faq.append((
        f"كيف أتواصل مع {short} قبل الذهاب إليها؟",
        f"لعدد {cc['phone']} سجلاً من {short} رقم هاتف منشور، ولعدد {cc['facebook']} سجلاً صفحة "
        f"تواصل، بينما مواعيد العمل مسجلة لعدد {cc['hours']} سجلاً فقط، فاتصل قبل الذهاب للتأكد "
        f"من المواعيد وتوفر الخدمة أو الصنف المطلوب.",
    ))
    return faq


def sector_intro_html(slug, sector_name, recs, total_records, villages_by_id, subnames):
    """Visible intro block placed before the sector listing (item 8).
    Returns (html, faq_pairs)."""
    short = SHORT.get(slug, sector_name)
    guide1, guide2 = GUIDE.get(slug, ("", ""))
    n = len(recs)
    areas = Counter(area_key(r) for r in recs)
    d1, d2 = areas.get(("district", "n001"), 0), areas.get(("district", "n002"), 0)
    city_rest = areas.get(("city", None), 0)
    village_recs = sum(v for (k, _), v in areas.items() if k == "village")
    village_ids = {aid for (k, aid) in areas if k == "village"}
    cc = _contact_counts(recs)
    named, unclassified = _sub_counts(recs, subnames)

    dist = (
        f"يضم قسم {sector_name} حالياً {n} سجلاً منشوراً في الدليل، أي {_pct_text(n, total_records)}٪ "
        f"من إجمالي سجلاته البالغ {total_records} سجلاً. "
    )
    if d1 or d2:
        dist += (
            f"يتوزع هذا العدد جغرافياً بواقع {d1} سجلاً في حي أول و{d2} سجلاً في حي ثانٍ "
            f"و{city_rest} سجلاً داخل مدينة المحلة الكبرى دون تحديد حي في بياناته المنشورة، "
        )
    else:
        dist += (
            f"وكل سجلات {short} داخل المدينة منسوبة إلى مدينة المحلة الكبرى دون تحديد حي "
            f"في بياناتها المنشورة، وعددها {city_rest} سجلاً، "
        )
    if village_recs:
        top_villages = sorted(
            ((villages_by_id.get(aid, {}).get("name_ar", aid), c)
             for (k, aid), c in areas.items() if k == "village"),
            key=lambda x: -x[1])[:2]
        dist += (
            f"و{village_recs} سجلاً في قرى المركز موزعة على {len(village_ids)} قرية، "
            f"أعلاها عدداً في هذا القسم {_join_counts(top_villages)}. "
        )
    else:
        dist += (
            f"ولا توجد سجلات من {short} منسوبة إلى قرية بعينها حتى الآن، "
            f"فكل ما هو منشور في القسم داخل المدينة. "
        )
    dist += (
        f"وتُحسب أرقام {short} في هذه الصفحة من البيانات المنشورة نفسها عند كل تحديث، "
        f"فتتغير كلما اعتُمدت سجلات جديدة أو اكتملت بيانات قائمة."
    )

    if named:
        subs_txt = (
            f"أكثر التصنيفات الفرعية المسجلة داخل قسم {sector_name} هي "
            f"{_join_counts(named[:5])}، مرتبة بحسب عدد السجلات المنشورة في كل تصنيف. "
        )
    else:
        subs_txt = (
            f"لم تُصنف سجلات قسم {sector_name} فرعياً بعد، فتظهر كلها في القائمة أسفل الصفحة "
            f"تحت اسم القسم دون تصنيف أدق، ويعتمد التمييز بينها على اسم النشاط وتخصصه المسجل "
            f"في صفحة كل نشاط. "
        )
    if unclassified and named:
        subs_txt += (
            f"ويوجد إلى جانب ذلك {unclassified} سجلاً في {short} دون تصنيف فرعي مسجل، "
            f"فتظهر في القائمة دون تصنيف، ويمكن الوصول إليها بالبحث بالاسم أو بالمنطقة. "
        )
    subs_txt += (
        f"ولعدد {cc['phone']} سجلاً من {short} رقم هاتف منشور، ولعدد {cc['facebook']} سجلاً صفحة "
        f"تواصل، ولعدد {cc['coords']} سجلاً إحداثيات موقع تفتح على الخريطة من صفحة النشاط."
    )

    howto = (
        f"للوصول بسرعة داخل {short}، ابدأ بعمودي التصنيف والمنطقة في القائمة أسفل الصفحة، ثم افتح "
        f"صفحة النشاط لمراجعة العنوان ووسائل التواصل قبل الذهاب. وإذا عرفت الاسم أو جزءاً منه، "
        f"استخدم بحث الرئيسية أو صفحة التصفح والفلترة مع اختيار قسم {sector_name} وفلتر الهاتف "
        f"أو واتساب، وأسفل القائمة روابط {short} بحسب المنطقة حيثما كفى العدد لصفحة مستقلة."
    )

    faq = sector_faq(slug, sector_name, recs, total_records, villages_by_id, subnames)
    faq_html = "".join(
        f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in faq)

    html_out = (
        '<div class="wrap body"><section class="prose sector-intro">'
        f"<h2>عن {e(sector_name)} في المحلة الكبرى ومركزها</h2>"
        f"<p>{e(guide1)}</p><p>{e(dist)}</p>"
        f"<h2>تصنيفات {e(short)} وتوزيعها المسجل</h2>"
        f"<p>{e(subs_txt)}</p><p>{e(guide2)}</p>"
        f"<h2>كيف تصل إلى ما تبحث عنه في {e(short)}؟</h2>"
        f"<p>{e(howto)}</p>"
        f"<h2>أسئلة شائعة عن {e(short)} في المحلة الكبرى</h2>"
        f"{faq_html}"
        "</section></div>"
    )
    return html_out, faq


def faq_ld(faq):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}}
                           for q, a in faq]}


def area_label(kind, aid, villages_by_id):
    if kind == "district":
        return DISTRICT_SHORT[aid]
    return villages_by_id.get(aid, {}).get("name_ar", aid)


def combo_title(slug, sector_name, kind, aid, villages_by_id):
    """H1/title carrying both terms (item 12)."""
    short = SHORT.get(slug, sector_name)
    label = area_label(kind, aid, villages_by_id)
    if kind == "district":
        return f"{short} في {label} — المحلة الكبرى"
    return f"{short} في {label} — مركز المحلة الكبرى"


def combo_description(slug, sector_name, kind, aid, recs, sector_total,
                      area_total, villages_by_id, subnames):
    """100-150 unique descriptive words from the combo's own records."""
    short = SHORT.get(slug, sector_name)
    label = area_label(kind, aid, villages_by_id)
    n = len(recs)
    cc = _contact_counts(recs)
    named, unclassified = _sub_counts(recs, subnames)
    if kind == "district":
        other_id = "n002" if aid == "n001" else "n001"
        context = f"{label} أحد حيي مدينة المحلة الكبرى بمحافظة الغربية"
    else:
        unit = villages_by_id.get(aid, {}).get("local_unit")
        context = (f"{label} قرية تابعة لوحدة {unit} بمركز المحلة الكبرى، محافظة الغربية"
                   if unit else f"{label} قرية بمركز المحلة الكبرى، محافظة الغربية")
    sentences = [
        f"تضم هذه الصفحة {n} سجلاً من {short} في {label}، و{context}.",
        f"يمثل العدد {_pct_text(n, sector_total)}٪ من سجلات قسم {sector_name} البالغة {sector_total} "
        f"سجلاً، و{_pct_text(n, area_total)}٪ من أنشطة {label} المسجلة وعددها {area_total} نشاطاً.",
    ]
    if named:
        sentences.append(
            f"أكثر تصنيفات {short} في {label} هي {_join_counts(named[:4])}.")
    if unclassified:
        sentences.append(
            f"ويوجد {unclassified} سجلاً من {short} في {label} دون تصنيف فرعي مسجل.")
    contact = (
        f"لعدد {cc['phone']} سجلاً من {short} في {label} رقم هاتف منشور، ولعدد {cc['facebook']} "
        f"سجلاً صفحة تواصل، ولعدد {cc['address']} سجلاً عنوان تفصيلي، ولعدد {cc['coords']} سجلاً "
        f"إحداثيات موقع.")
    if len(" ".join(sentences + [contact]).split()) > 112:
        contact = (
            f"لعدد {cc['phone']} سجلاً من {short} في {label} رقم هاتف منشور، ولعدد "
            f"{cc['facebook']} سجلاً صفحة تواصل منشورة.")
    sentences.append(contact)
    sentences.append(
        f"افتح صفحة أي نشاط من قائمة {short} في {label} لمراجعة عنوانه ووسائل التواصل المنشورة، "
        f"واتصل قبل الذهاب للتأكد من المواعيد وتوفر الخدمة أو الصنف المطلوب، فمواعيد العمل "
        f"مسجلة لعدد {cc['hours']} سجلاً فقط هنا.")
    text = " ".join(sentences)
    # Land inside 100-150 words with honest, record-derived additions.
    if len(text.split()) < 105:
        names = "، ".join(r["name_ar"] for r in recs[:3])
        text += (f" ومن الأسماء المسجلة ضمن {short} في {label} على سبيل المثال {names}، "
                 f"وتجد بقية الأسماء في القائمة أسفل الصفحة مع تصنيف كل نشاط وبيان توفر "
                 f"رقم هاتف منشور له.")
    if len(text.split()) < 100:
        text += (f" وإذا لم تجد ما تبحث عنه داخل {label}، وسّع البحث إلى قائمة قسم "
                 f"{sector_name} كاملة أو صفحة المنطقة لرؤية بقية أنشطتها.")
    return text
