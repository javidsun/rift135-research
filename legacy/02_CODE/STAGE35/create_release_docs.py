from pathlib import Path
import pandas as pd,json,hashlib,datetime,os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parent;out=root/'results'
s=pd.read_csv(out/'PRIMARY_HOLDOUT_SCORECARD.csv');f=pd.read_csv(out/'RISK_FORECAST_SECONDARY.csv');t=pd.read_csv(out/'TURNOVER_SECONDARY.csv');p=pd.read_csv(out/'COST_STRESS_SECONDARY.csv');y=pd.read_csv(out/'ANNUAL_HOLDOUT_SCORECARD.csv');r=json.loads((out/'HOLDOUT_EXECUTION_RECEIPT.json').read_text())
wd=Path('/mnt/data/rift_v041_work')
# No hard-coded colors; matplotlib uses its defaults.
fig,ax=plt.subplots(figsize=(9.4,5.0))
xs=[0,1,2];width=.36
ax.bar([i-width/2 for i in xs],[3.30,5.97,5.50],width,label='2022–2024 development (v0.40)')
ax.bar([i+width/2 for i in xs],s.risk_improvement_pct,width,label='2025–2026 holdout (v0.41)')
ax.set_xticks(xs,['1 trading day','3 trading days','5 trading days'])
ax.set_ylabel('Reduction in equal-notional risk-budget MSE (%)')
ax.set_title('RIFT-135 — Ridge versus Vol20: development and holdout')
ax.axhline(0,linewidth=0.8);ax.legend();fig.tight_layout();fig.savefig(root/'RIFT135_v041_DEV_VS_HOLDOUT.png',dpi=170);plt.close(fig)
fig,ax=plt.subplots(figsize=(8.4,4.7))
xx=[0,1,2];ww=.35
ax.bar([i-ww/2 for i in xx],t.turnover_proxy_ridge*100,ww,label='Ridge exposure changes')
ax.bar([i+ww/2 for i in xx],t.turnover_proxy_vol20*100,ww,label='Vol20 exposure changes')
ax.set_xticks(xx,['1 day','3 days','5 days']);ax.set_ylabel('Average absolute change in exposure weight (percentage points)')
ax.set_title('Higher rebalancing activity is a cost risk, not verified transaction costs')
ax.legend();fig.tight_layout();fig.savefig(root/'RIFT135_v041_TURNOVER.png',dpi=170);plt.close(fig)

report=f'''# RIFT-135 — Master v0.41 / Stage35 (2026-10-27)

## هدف اصلی
پیدا کردن Alpha جهت‌دار خالص و قابل‌معامله در افق‌های **دقیقاً ۱، ۳، ۵ جلسه معاملاتی**، با کنترل P-I-T، هزینهٔ معامله، تغییر رژیم و دادهٔ OOS. پیش‌بینی بهتر ریسک و بودجهٔ ریسک **معادل Alpha خالص نیست**. وضعیت Real Trading: **NO-GO**.

## تصمیم و نتیجه این مرحله
تأیید صریح کاربر برای گشودن یک‌باره Holdout سال‌های ۲۰۲۵–۲۰۲۶ دریافت شد. مدل Ridge/Vol20/Range5 بدون تغییر در مدل، فیچر، alpha=10، روش مقیاس‌دهی، وزن‌گذاری و سطح معنی‌داری، فقط با آموزش ۲۰۲۰–۲۰۲۴ اجرا شد. ۲۰۲۵ تا پایان سپتامبر ۲۰۲۶ فقط برای امتیازدهی استفاده شد؛ بازآموزی پس از مشاهده نتیجه وجود ندارد. با این حال **یک اصلاح ضروریِ تقویم تعطیلات زودهنگام، پس از امتیازدهی اولیه** انجام شد؛ بنابراین این آزمون را *audit-corrected consumed holdout evidence* و نه «یک تأیید کاملاً کور و دست‌نخورده» می‌نامیم.

### نتیجه اصلی: کاهش خطای رسیدن به بودجه ریسک، با مجموع سرمایه روزانه دقیقاً برابر با Vol20

| افق | تعداد پیش‌بینی | تعداد روز | کاهش MSE | p-HAC10 | q-BH (فقط ۱/۳) | ۲۰۲۵ | ۲۰۲۶ تا سپتامبر | نتیجه پروتکل |
|---|---:|---:|---:|---:|---:|---:|---:|---|
'''
for rr in s.itertuples():
 q=f'{rr.q_bh2_primary:.6f}' if pd.notna(rr.q_bh2_primary) else 'ثانویه / ندارد'
 report+=f'| {rr.horizon} | {rr.test_rows:,} | {rr.trade_decision_days} | **{rr.risk_improvement_pct:+.3f}%** | {rr.p_two_sided:.6f} | {q} | {rr.improve_year_2025_pct:+.3f}% | {rr.improve_year_2026_pct:+.3f}% | {"Research PASS" if rr.preregistered_holdout_pass else "فقط گزارش ثانویه"} |\n'
report+='''
- دو افق **۱ و ۳** طبق شروط ازپیش‌ثبت‌شده q<0.05، بهبود هر دو سال و برابری مواجهه سرمایه، عبور کردند. **۵ روز فقط تحلیل ثانویه است، حتی با p کوچک**؛ نباید قاعده پذیرش را پس از نتیجه عوض کنیم.
- تا پایان ۲۰۲۶-۰۹-۳۰، جمع وزن Ridge و Vol20 در هر تاریخ تصمیم با خطای حداکثر ~۷e-۱۵ مساوی است؛ سقف و کف وزن [۰٫۵، ۱٫۵].
- خروجی اولیه قبل از اصلاح تقویم محفوظ است. تغییرات تصحیح‌شده کوچک بودند اما شفافیت اجباری است؛ به دلیل اصلاح بعد از اولین نمره، داده ۲۰۲۵+ دیگر «کاملاً کور/دست‌نخورده» نیست و نباید برای تنظیم مدل استفاده شود.

### کیفیت پیش‌بینی magnitude (ثانویه)

| افق | کاهش خطای MSE Ridge نسبت به Vol20 کالیبره‌شده |
|---|---:|
'''
for rr in f.itertuples():report+=f'| {rr.horizon} روز | {rr.mse_improvement_pct:+.3f}% |\n'
report+='''
## منابع واقعی و کنترل P-I-T
- ۲۱ CSV دقیقه‌ای اصلی Alpaca SIP از ژانویه ۲۰۲۵ تا سپتامبر ۲۰۲۶: **۳٬۸۲۳٬۳۸۸ ردیف اصلی**، تک‌تک SHA256ها و تعداد سطرها با رسید داخل ZIP اصلی بررسی شدند؛ جدول روزانه خام **۴٬۸۰۷ ردیف ticker-day**.
- از اینها **۴٬۷۶۵** ردیف از گیت کیفیت بازار گذشتند؛ برای پیش‌بینی، پنجره ۲۰ جلسه پیشین و وجود close آینده ضروری بوده است. آموزش تاریخی اصلی فقط از ۱۳٬۸۳۸ ردیف روزانه ۲۰۲۰–۲۰۲۴ است.
- **اصلاح حیاتی جلسات تعطیلی نیمه‌وقت ۲۰۲۵**: ۲۰۲۵-۰۷-۰۳، ۲۰۲۵-۱۱-۲۸ و ۲۰۲۵-۱۲-۲۴ بازار نقدی نیویورک ساعت ۱۳:۰۰ ET بسته شد. اجرای نخست تا ۱۶:۰۰ را اشتباه به RTH نسبت می‌داد؛ ۳۲ اختلاف close در این سه تاریخ ثبت شد. اصلاح با تقویم رسمی NYSE که از ۲۰۲۴ موجود بوده، انجام شد و اختلاف open/close با سری مرجع برای **همه ردیف‌های بازسازی‌شده به صفر رسید**. اولین امتیازدهی و هر دو پروتکل pre-score نیز داخل این Master حفظ شده‌اند.
- **یک مغایرت پیش از مشاهده Holdout**: فیلد `rth_range_pct` در خلاصه روزانه، با تعریف تاریخی `Range5=(high-low)/close` یکسان نبود؛ بنابراین ویژگی Range5 از High/Low اصلیِ minute bars بازسازی شد؛ گزارش و دلیل اصلاح قبل از decode ذخیره گردید.
- رویداد NFLX split ۱۰:۱ شروع معاملات ۲۰۲۵-۱۱-۱۷ با سند رسمی Netflix تأیید شد؛ factorهای تمام نمادها از قبل در Master بودند ولی هنوز crosscheck کامل vendor ندارند. هیچ dividend-adjusted total return ادعا نمی‌شود.
- **مقادیر اقتصادی ALFRED (۱٬۷۷۱ ردیف) همچنان PIT_QUARANTINED**: تاریخ vintage به‌تنهایی گواه زمان انتشار intraday نیست. هیچ مقدار macro برای مدل استفاده نشده است.

## کنترل صحت اجرای مدل قدیمی
مدل یک‌روزهٔ ۲۰۲۴ (۲٬۷۶۱ پیش‌بینی)، با همان داده/پیاده‌سازی دوباره محاسبه شد و بیشترین اختلاف نسبت به پیش‌بینی ذخیره‌شدهٔ Stage32 فقط کمتر از ۱e−۱۰ بود. این کنترل مانعِ تعویض بی‌صدای مدل فریز‌شده است. SHA واقعی والد v0.40 از خود فایل و رسید مستقل Library برابر با `3c56d9697d5ee7e39c5e294d6037e163358a8522600c656aa5bf39deb3d45d4e` است. هش اشتباهیِ ذکرشده در گفتگوی قبلی، در یادداشت اصلاح SHA نگهداری می‌شود.

## آیا سود قابل‌معامله داریم؟ خیر
- اختلاف بازده امضادارِ OHLC **در هیچ افقی معنادار نیست** و برای ۱ و ۳ روز میانگین اختلاف Ridge نسبت به Vol20 منفی است. این تحلیل تنها سناریوی قیمت Open کندل بعد/Close روز خروج است، بدون bid/ask NBBO، کارمزد واقعی، Slippage، Cash Dividend و وضعیت معاملات هم‌پوشان.
- نبود کلید Alpaca در محیط: **۰ رکورد Quote واقعی** و **۰ تأیید Fill**. حساب یا کلید خصوصی کاربر افشا/تقاضای ارسال در چت نشده است. در هزینه‌های فرضی ۵/۱۰/۲۵ bps هر طرف، صرفاً Stress Test انجام شده؛ این اعداد هزینه واقعی نیستند.
- Turnover وزن‌های Ridge بالاتر از Vol20 است که ممکن است بخشی از منافع پوشش ریسک را خنثی کند. همچنین Tail Breach لزوماً در همه سال/افق کمتر نیست.
- ۲۰۲۵+ هم‌اکنون **CONSUMED** است؛ آزمون آینده باید روی داده forward جدید یا منبع بیرونی مستقل باشد. استفاده دوباره از همین holdout برای انتخاب نسخه/پارامتر ممنوع است.
- **گرچه نتایج اصلی خوب است، آن‌ها فقط پذیرش پژوهشیِ مدل بودجه ریسک هستند، نه تأیید معامله زنده یا Alpha.**

## رجیستری منابع و مراجع
- Netflix Split 2025: https://ir.netflix.net/investor-news-and-events/financial-releases/press-release-details/2025/Netflix-Announces-Ten-For-One-Stock-Split/default.aspx
- NYSE early closes 2025: https://ir.theice.com/press/news-details/2024/NYSE-Group-Announces-2025-2026-and-2027-Holiday-and-Early-Closings-Calendar/default.aspx
- Alpaca Historical Quotes: https://docs.alpaca.markets/us/reference/stockquotes-1
- Alpaca Data entitlements: https://docs.alpaca.markets/us/v1.1/docs/market-data-faq
- ALFRED realtime: https://fred.stlouisfed.org/docs/api/fred/realtime_period.html

## درس پایدار و مرحله بعد
**یک مدل برای پیش‌بینی magnitude/ریسک می‌تواند از رقیب بهتر باشد، بدون اینکه direction alpha یا net PnL ایجاد کند.** این نتیجه باید در قوانین دائمی ثبت شود. قدم بعدی **forward paper-only shadow** روی زمان‌های بعد از سپتامبر ۲۰۲۶، با بودجهٔ ریسک ثابت، هزینه Quote واقعی و Total Return/Dividend است؛ نه جست‌وجو روی Holdout مصرف‌شده. وضعیت رسمی Real Trading: **NO-GO**.
'''
(root/'STAGE35_REPORT_FA.md').write_text(report)

learn='''# RIFT-135 — آموخته‌های دائم v0.41

1. شکست راهبردهای جهت‌دار v0.37 و v0.38 را حفظ کن؛ بهبود magnitude ریسک، خودِ Alpha نیست.
2. ۲۰۲۵+ اکنون مصرف شده است. حتی با نتیجه مثبت، دیگر از این داده برای Grid Search یا انتخاب نسخه استفاده نکن.
3. Ridge با Vol20+Range5+شناسه نماد، همان alpha=10 و StandardScaler آموزش‌محور؛ هیچ feature/evaluation horizon تغییر پس از unlock مجاز نبود.
4. منصفانه‌بودن: exposure equal-sum در هر تاریخ و افق با cap/floor ثابت، بدون outcome.
5. پیش‌ثبت قبل از decode و قبل از نمره با بعد از آن فرق دارد. پیش از decode یک ناسازگاری Range5 اصلاح شد؛ پس از نخستین score، خطای تعطیلی نیمه‌وقت اصلاح و کاملاً مستند شد؛ عنوان **pristine one-shot** ممنوع.
6. نیم‌روز NYSE را تا ۱۳:۰۰ ET بساز؛ تعطیلی را به شکل تقویم رسمی historical exchange نگهدار، نه ساعت ثابت ۱۶:۰۰.
7. `rth_range_pct` خلاصه بدون کنترل واحد/مخرج نمی‌تواند جایگزین Feature تاریخی شود. تعریف historical Range5 فقط ((high-low)/close) rolling 5 است.
8. SHA اظهارشده در گفتگو با SHA فایل متفاوت بود؛ حقیقت = bytes+Library build receipt، نه متن گفتگو.
9. حتی با موفقیت آزمون ریسک ۱ و ۳ روز و شواهد جانبی ۵ روز، معامله واقعی NO-GO است چون Quote، Fill و Dividend PnL واقعی موجود نیست.
10. پژوهش RIFT-135 مستقل از NASDAQ AI؛ همه نسخه‌ها و داده‌ها حفظ شوند.
'''
(root/'LEARNINGS_FA.md').write_text(learn)

rules='''# RIFT-135 — Rules v0.41

- Canonical source: v0.41 Master (additive child of v0.40); retain all 656 old ZIP members exactly.
- ONLY 1, 3 and 5 trading-session horizons.
- Keep all original raw minute data, original test receipts, earlier hypotheses, QA failures and both 2025+ pre/post early-close fix results.
- **Holdout 2025-01 through 2026-09 is CONSUMED.** Never tune, optimize, retrain on it, then call it independent OOS.
- Research-primary risk utility: 1- and 3-session equal-daily-notional Ridge versus training-calibrated Vol20, BH2, both held-out calendar periods positive. 5-session secondary only; no posthoc promotion.
- PIT gating: ALFRED requires verified public first-available timestamps. Any event graph/consensus without verified PIT remains research-only.
- Tradability gating: true NBBO/quote/fill, corporate actions, total return including dividends, market-access/transaction costs and a valid causal execution timeline required.
- **NO-GO for real trading and no proven net directional alpha**, irrespective of risk-budget score improvement.
- All future model selection must use NEW forward data; retain exact contradictory evidence and no selective reporting.
- Any error discovered before/after outcome visibility must be timestamped; method amendments after result must not be presented as preregistration.
'''
(root/'RULES_v041.md').write_text(rules)
import yaml
ruleyaml={'schema_version':1,'project':'RIFT-135','master':'v0.41','horizons':[1,3,5],
'holdout_2025_to_sep_2026':{'state':'CONSUMED','allowed_future_use':'audit_only_not_model_selection',
 'data_integrity_amendment_after_initial_score':True,'pristine_single_blind_test':False},
'risk_model':{'training_end':'2024-12-31','model':'Ridge(alpha=10)','features':['Vol20','Range5','symbol'],
 'primary_horizons':[1,3],'secondary_horizon':[5],'matched_daily_exposure':True,
 'study_primary_pass_count':int(s[s.preregistered_holdout_pass].shape[0]),'status':'RESEARCH_PASS_WITH_POSTSCORE_QA_AMENDMENT'},
'execution':{'verified_nbbo_quotes':0,'dividend_total_return_verified':False,'real_trading':'NO_GO','net_alpha':'NOT_PROVEN'},
'provenance':{'all_parent_files_lossless':True,'parent_master':'v0.40', 'decision_log_required':True}}
(root/'RULES_v041.yaml').write_text(yaml.safe_dump(ruleyaml,sort_keys=False,allow_unicode=True))
(root/'DECISION_LOG_v041.yaml').write_text(yaml.safe_dump({'schema_version':1,'project':'RIFT-135','decisions':[
 {'id':'STAGE35-SPLIT-SOURCE','decision':'Use original minute bars for exact range feature','timing':'BEFORE_HOLDOUT_DECODE','reason':'derived rth_range_pct not equal historical Range5'},
 {'id':'STAGE35-EARLY-CLOSE','decision':'Use official 13:00 ET on 2025-07-03/11-28/12-24','timing':'AFTER_INITIAL_HOLDOUT_SCORE','reason':'32 raw/derived close conflicts, official ICE calendar; no model params changed','first_score_preserved':True},
 {'id':'STAGE35-RISK','decision':'Research positive for matched risk loss horizons 1,3','promotion':'RESEARCH_ONLY_NOT_TRADING','caveat':'post-score QA correction disclosed'},
 {'id':'STAGE35-HOLDOUT','decision':'Mark 2025-2026 Sep as CONSUMED','action':'new forward data required for next independent test'},
 {'id':'STAGE35-TRADING','decision':'NO_GO','reason':'no verified NBBO/quotes/dividends/net alpha'}]},sort_keys=False,allow_unicode=True))
(root/'ADR-0041.md').write_text('''# ADR-0041 — Frozen 2025+ Holdout and Early-Close Reconciliation\n\n**Accepted for archival evidence only; trading NO-GO.** Parent v0.40 preserved. We keep both prereg versions, first-score output and post-score calendar QA amendment. Source of truth for RTH is verified monthly 1min bars combined with 2025 official 13:00 NYSE early closes. The original test dataset is consumed. Ridge matched exposure 1/3-day risk results remain research-positive after repair, but sample is no longer a fully pristine one-shot confirmation because data-integrity change followed viewing initial scores. Net alpha has not been proven.\n''')
(root/'RFC-0041.md').write_text('''# RFC-0041 — Convert Risk Forecast Evidence to Forward Execution Research\n\n**Goal:** Evaluate risk forecasting and net alpha strictly across 1/3/5 sessions without holdout reuse. Preserve v0.37–v0.40 negatives. Freeze Ridge model and weight constraints. Future forward data begins after 2026-09-30; collect authenticated historical SIP NBBO near assumed entry/exit, dividends and split adjustments with PIT; pre-register transaction costs, tail loss, drawdown and live-free paper execution. No automatic capital trading. Retain signed outcomes, partial data gates and all failure receipts in Markdown and YAML. No data source access claim without data receipts.\n''')
(root/'REPRODUCE.md').write_text('''# Stage35 reproducibility\n\nRun `python holdout_v041.py --master PARENT_v040.zip --prereg PREREGISTRATION_HOLDOUT_v041_AMENDED.yaml --out results` in a clean Python >=3.11 environment with pandas, scipy, sklearn, numpy, PyYAML. Original Stage32 and Stage34 modules extracted from the SAME Master are imported via code/02_CODE/STAGE32 and /STAGE34. This study is already scored and 2025+ consumed, so re-execution is strictly for deterministic audit, not a new OOS test.\n\n`pytest -q test_stage35.py` runs regression, provenance, source calendar and matched-exposure QA. Never substitute derived `rth_range_pct` for original range feature. Explicitly preserve both pre/post holiday correction scores.\n''')
print('Created docs/charts',len(list(root.glob('*.md'))), 'primary',s[['horizon','risk_improvement_pct','q_bh2_primary']].to_dict('records'))
