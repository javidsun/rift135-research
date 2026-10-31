"""Render frozen Stage34 results, never infer live tradable returns."""
from pathlib import Path
import pandas as pd, math, json, hashlib
import numpy as np
import yaml
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
sc=pd.read_csv(ROOT/'derived/EXPOSURE_MATCHED_SCORECARD.csv')
pnl=pd.read_csv(ROOT/'derived/SIGNED_PNL_OHLC_PROXY.csv')
turn=pd.read_csv(ROOT/'derived/WEIGHT_TURNOVER_CAPS.csv')
receipt=json.loads((ROOT/'derived/EXECUTION_RECEIPT.json').read_text())
rows=[]
for h in [1,3,5]:
 vals=sc[sc.horizon==h]
 a=vals[vals.comparator=='cal_vol20'].iloc[0];b=vals[vals.comparator=='cal_range5'].iloc[0]
 rows.append(f"| {h} | {a.relative_improvement*100:+.2f}% | {a.q_BH_6:.5f} | {b.relative_improvement*100:+.2f}% | {b.q_BH_6:.5f} | {'DEV PASS' if bool(a.promote) else 'NOT PASSED'} |")
table='\n'.join(rows)
yrs=[]
for h in [1,3,5]:
 a=sc[(sc.horizon==h)&(sc.comparator=='cal_vol20')].iloc[0]
 yrs.append(f"| {h} | {a.improvement_2022*100:+.2f}% | {a.improvement_2023*100:+.2f}% | {a.improvement_2024*100:+.2f}% |")
pnlrows=[]
for h in [1,3,5]:
 x=pnl[(pnl.horizon==h)&(pnl.comparator=='cal_vol20')].iloc[0]
 pnlrows.append(f"| {h} | {x.avg_daily_proxy_diff*100:+.4f}% | {x.p_two_sided:.4f} | {'پذیرفته نشد' if x.p_two_sided>=.05 else 'نیازمند بازبینی چندآزمونی'} |")
turnrows=[]
for h in [1,3,5]:
 x=turn[(turn.horizon==h)&(turn.comparator=='cal_vol20')].iloc[0]
 turnrows.append(f'| {h} | {x.turnover_ratio:.3f}× | {x.weight_at_upper_cap_ridge*100:.1f}% | {x.weight_at_upper_cap_baseline*100:.1f}% |')
md=f'''# RIFT-135 — Stage34 / Master v0.40 — گزارش پژوهشی (۲۷ اکتبر ۲۰۲۶)

## هدف اصلی، فراموش نشده است
کشف مزیت **واقعی و قابل‌معامله** در افق‌های دقیقاً ۱، ۳ و ۵ روز معاملاتی. موفقیت فرعی در *پیش‌بینی بزرگی حرکت* یا *خطای بودجه ریسک* به‌تنهایی به معنای کسب Alpha جهت‌دار، Sharpe مثبت یا سود خالص نیست. معامله واقعی همچنان `NO-GO` است.

## شواهد قدیمی که حفظ و مبنا قرار گرفتند
- v0.37: آزمایش ۱۲ قاعده رتبه‌بندی و انتخاب سهم، ۰ از ۱۲ معنادار؛ هیچ نتیجه منفی کنار گذاشته نشد.
- v0.38: Ridge(Vol20+Range5+ticker) روی داده توسعه، کاهش MSE پیش‌بینی قدر مطلق بازده در برابر baseline پویای Vol20 به‌ترتیب **۸٫۰۰/۶٫۱۹/۷٫۶۹٪** برای ۱/۳/۵ روز؛ یافته DEV-only و مشمول خطر data snooping انباشته.
- v0.39: سیاست بودجه ریسک با Ridge در مقایسه با Vol20 بدون برابرکردن مواجهه **۱۰٫۴۷/۱۹٫۳۸/۲۲٫۹۶٪** بهبود نشان داده بود، ولی سرمایه Ridge کمتر بود؛ ۰ از ۶ سناریوی ارتقای v0.39 پاس شد.

## Stage34: پرسش، منابع و پیش‌ثبت
**آیا با دقیقاً برابرکردن مجموع مواجهه سرمایه در هر تاریخ تصمیم می‌توان بهبود را حفظ کرد؟**
- پیش‌ثبت قبل از اجرای Stage34: `{receipt['preregistration_sha256']}`، ID `RIFT135-DEV-20261027-06`.
- منبع ثابت: ۲۴٬۵۵۲ رکورد پیش‌بینی OOS توسعه از ۲۰۲۲ تا ۲۰۲۴ برای ۱۱ نماد، سه افق. هر نمونه برای دو Baseline ارزیابی شد (**۴۹٬۱۰۴ سطر ledger**). شاهد منشأ: SHA-256 `{receipt['source_prediction_sha256']}`؛ دیتاست روزانه SHA-256 `{receipt['source_daily_sha256']}`.
- در هر تاریخ/افق، وزن‌های Ridge با یک ضریب مشترک و سقف/کف ۰٫۵ و ۱٫۵ تنظیم شدند تا جمع آن‌ها دقیقاً برابر جمع وزن Baseline باشد. **هیچ داده آینده یا سود محقق‌شده‌ای در محاسبه ضریب نیست.** بیشترین اختلاف کل وزن‌ها در تمام روزها: `{receipt['max_total_exposure_error']:.2e}` (آستانه ۱e−۹).
- معیار اصلی: MSE انحراف `weight * abs(realized_return)` از بودجه `0.015*sqrt(h)`؛ HAC/Newey-West روی اختلاف میانگین هر روز با lag=10، و BH در خانواده شش‌تایی آزمون‌ها؛ شرط قبولی توسعه: q<۰٫۰۵ و علامت مثبت در هر سه سال و انطباق وزن‌ها.
- قفل داده‌های بازار ۲۰۲۵ به بعد باز نشد. این ارزیابی همچنان **داده توسعه مکرراً استفاده‌شده** است، نه آزمون تأیید مستقل تازه.

## نتایج PRIMARY با مواجهه برابر — درصد *کاهش خطای ریسک* (بیشتر بهتر است)
| افق | نسبت به Vol20 | q-BH6 | نسبت به Range5 | q-BH6 | نتیجه مقایسه Vol20 |
|---:|---:|---:|---:|---:|---|
{table}

**۲ از ۶ مقایسه معیارهای ازپیش‌ثبت‌شدهٔ صرفاً توسعه را پاس کردند** (۱ و ۳ روز در برابر Vol20). افق ۵ روز باوجود علامت مثبت q=۰٫۰۶۴۹ شد، و مقایسه‌های Range5 پاس نشدند. **این به معنای تأیید تولید یا معامله نیست.** حجم نمونه بازار و دوره ارزیابی به لحاظ independent validation محدود است.

### ثبات سالانه نسبت به Vol20، مواجهه برابر
| افق | ۲۰۲۲ | ۲۰۲۳ | ۲۰۲۴ |
|---:|---:|---:|---:|
{'\n'.join(yrs)}

علامت بهبود در سه سال برای Vol20 مثبت است، اما شدت اثر در ۲۰۲۲ و ۲۰۲۴ کمتر از ۲۰۲۳ است. در برخی موارد نرخ عبور از آستانه ۲×بودجه ریسک بالاتر از Baseline می‌رود؛ بهبود MSE مساوی امنیت بهتر در همه tail criteria نیست.

### Turnover و استفاده از سقف اهرم
| افق | نسبت میانگین تغییر قدر مطلق وزن Ridge/Vol20 | درصد وزن Ridge در سقف ۱٫۵ | درصد وزن Vol20 در سقف ۱٫۵ |
|---:|---:|---:|---:|
{'\n'.join(turnrows)}

در برابر Vol20، Ridge matched وزن خود را در میان روزهای متوالی بیشتر تغییر می‌دهد؛ این می‌تواند هزینه‌های بازتنظیم سبد را افزایش دهد. این اعداد **turnover-proxy** هستند، نه معاملات و Fill واقعی.

## مسئله مهم Corporate Actions: حل در محاسبه برچسب امضادار
برای ۳۰ نمونه منحصربه‌فرد (۶۰ سطر به‌دلیل دو comparator) از پنجره‌های گذر از ۵ رویداد split، نسبت خام `close(t+h)/open(t+1)` با قدر مطلق بازده موجود در Stage32 ناسازگار بود. به‌جای حذف این نمونه‌ها یا سرهم‌کردن سود، نسبت تعدیل ۲۰:۱ AMZN (شروع معاملات پس از split ۲۰۲۲-۰۶-۰۶)، ۲۰:۱ GOOGL (۲۰۲۲-۰۷-۱۸)، ۳:۱ TSLA (۲۰۲۲-۰۸-۲۵)، ۱۰:۱ NVDA (۲۰۲۴-۰۶-۱۰) و ۱۰:۱ AVGO (۲۰۲۴-۰۷-۱۵) از منابع رسمی به‌کار رفت.
نتیجه: قدر مطلق تمام **۲۴٬۵۵۲** بازده امضادار پس از اعمال split با برچسب ریسک Stage32 تا تلورانس ۵e−۹ برابر شد. فقط برچسب تاریخی اصلاح شد؛ هیچ Feature، وزن سیاست، پیش‌بینی قبلی یا دیتای ۲۰۲۵ تغییر نکرد. این رفع خطا **پس از کشف failure** است و در audit به‌عنوان amendment ثبت می‌شود، نه پیش‌ثبت اولیه.

منابع: [Amazon IR](https://ir.aboutamazon.com/faqs/default.aspx)، [Alphabet SEC](https://www.sec.gov/Archives/edgar/data/1652044/000165204422000029/goog-20220331.htm)، [Tesla IR](https://ir.tesla.com/press-release/tesla-announces-three-one-stock-split)، [NVIDIA IR](https://investor.nvidia.com/news/press-release-details/2024/NVIDIA-Announces-Financial-Results-for-First-Quarter-Fiscal-2025/)، [Broadcom IR](https://investors.broadcom.com/news-releases/news-release-details/broadcom-inc-announces-second-quarter-fiscal-year-2024-financial).

## نتیجه PnL امضادار — فقط OHLC proxy، بدون Dividend و Fill
| افق | اختلاف بازده خام Ridge منهای Vol20 به ازای هر سیگنال | p-HAC10 | ارزیابی |
|---:|---:|---:|---|
{'\n'.join(pnlrows)}

هیچ اختلاف بازده امضاداری از نظر آماری تأیید نشد. تست ۵/۱۰/۲۵ basis points در هر سمت به‌صورت **فرضی** اجرا شد؛ این اعداد spread واقعی یا سود خالص قابل معامله نیستند. معاملات روزانه ۳/۵روزه هم‌پوشانی دارند و جمع بازده سیگنال‌ها equity curve معتبر نمی‌سازد. شرکت‌ها شامل سوگیری survivor و dividend adjustment هنوز missing است.

## گیت داده و امکان انجام کار در این جلسه
- **ALFRED**: هر ۱٬۷۷۱ رکورد از پنج سری حفظ و دوباره audit شد؛ تعداد تأییدشده intraday PIT = **۰**؛ هیچ رکورد وارد مدل نشد. `realtime_start` معادل زمان رسمی نخستین انتشار عمومی نیست. منابع [ALFRED realtime](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html) و [BLS CPI releases](https://www.bls.gov/bls/news-release/cpi.htm).
- **Historical SIP NBBO**: مسیر رسمی [Alpaca historical quotes](https://docs.alpaca.markets/us/reference/stockquotes-1) شناسایی شد، اما `APCA_API_KEY_ID` و `APCA_API_SECRET_KEY` این محیط تنظیم نشده بودند: **۰ Quote دریافت‌شده**، `BLOCKED_CREDENTIAL`؛ از Bar به‌جای Bid/Ask استفاده نکردیم.
- **Dividends / Total Return**: splitهای این پنج مورد برای proxy اصلاح شدند، اما cash dividends برای تمام ۱۱ نماد دریافت نشده‌اند و Total Return کامل نداریم. `BLOCKED`.
- **Frozen pre-release CPI/NFP consensus** و روابط شبکه اقتصادی با وزن PIT هنوز وجود ندارند: `BLOCKED`. بازسازی ادعایی از داده‌های امروزی ممنوع است.
- **Final independent holdout (2025+)** باز و امتیازدهی نشد؛ قبل از Unlock نیازمند مجوز صریح و فریز مدل/معیارهاست.

## آنچه یاد گرفتیم و راه بعدی
1. از v0.37 آموختیم که ۱۲ آزمون جهت‌دار برتری معتبر نداشتند؛ جست‌وجوی بی‌پایان پارامترها روی همان دوره روش علمی نیست.
2. از v0.38 آموختیم که شدت حرکت قابل پیش‌بینی‌تر از جهت آن بوده؛ ولی MSE بهتر مساوی سود واقعی نیست.
3. از v0.39 آموختیم که «مدل ریسک بهتر» باید با **مواجهه سرمایه منصفانه** آزمایش شود؛ بسیاری از بهبودها به کمتر بودن سرمایه مربوط‌اند.
4. v0.40 نشان داد پس از برابرکردن دقیق مجموع وزن‌های روزانه نیز بخشی از بهبود Vol20 در ۱ و ۳ روز باقی می‌ماند؛ برای ۵ روز و Range5 شواهد کافی نداریم. Turnover و Tail Risk هم لزوماً بهتر نمی‌شوند.
5. داده امضادار بدون اعمال Split می‌تواند ۹۰٪ سقوط ساختگی ایجاد کند. این خطا پیدا، با پنج رویداد منبع‌دار اصلاح و به تست رگرسیون تبدیل شد؛ کنترل Cash Dividend هنوز لازم است.
6. تمام مقایسه‌ها اینجا روی development چندبار استفاده‌شده‌اند و آزمون مستقل **نمی‌شوند**، حتی اگر q کوچک باشد. باید مدل/قانون/معیار ثابت شود و پس از تأیید کاربر فقط یک بار آزمون قفل ۲۰۲۵+ انجام شود.
7. تا دریافت Quote واقعی و Total Return، صرفاً Risk Research ادامه دارد؛ نه Paper Execution معتبر، نه Real Trading.

**وضعیت انتشار این مرحله: `DEV_ONLY / 2-of-6 PRIMARY_CHECKS_PASS / NO_PROVEN_NET_ALPHA / TRADING_NO_GO`.**
'''
(ROOT/'research'/'REPORT_FA.md').write_text(md)
# charts from actual values only
vol=sc[sc.comparator=='cal_vol20'].sort_values('horizon')
fig,ax=plt.subplots(figsize=(8.7,4.3))
xs=np.array([0,1,2]);ax.bar(xs-.18,vol.original_unfair_relative_improvement*100,.36,label='Original (lower average exposure)')
ax.bar(xs+.18,vol.relative_improvement*100,.36,label='Matched daily total exposure')
ax.set_xticks(xs,['1 day','3 days','5 days']);ax.set_ylabel('Risk-target MSE improvement vs Vol20 (%)')
ax.set_title('RIFT-135: Why equal-capital control changes the result')
ax.legend(loc='upper left',fontsize=8);ax.grid(axis='y',alpha=.15);fig.tight_layout()
fig.savefig(ROOT/'charts'/'RIFT135_UNMATCHED_VS_MATCHED_v040.png',dpi=170)
plt.close(fig)
fig,ax=plt.subplots(figsize=(8.7,4.3));xp=np.arange(3);width=.25
for i,y in enumerate([2022,2023,2024]):ax.bar(xp+(i-1)*width,vol[f'improvement_{y}']*100,width,label=str(y))
ax.axhline(0,linestyle='--',linewidth=1);ax.set_xticks(xp,['1 day','3 days','5 days']);ax.set_ylabel('Matched-risk MSE improvement vs Vol20 (%)')
ax.set_title('RIFT-135: Annual development validation — not final holdout')
ax.legend();ax.grid(axis='y',alpha=.15);fig.tight_layout();fig.savefig(ROOT/'charts'/'RIFT135_EXPOSURE_MATCHED_BY_YEAR_v040.png',dpi=170);plt.close(fig)
print('written report',len(md),'bytes')
