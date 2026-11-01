from pathlib import Path
import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parents[1]
a=pd.read_csv(root/'derived'/'RISK_BUDGET_PRIMARY_SCORECARD.csv')
y=pd.read_csv(root/'derived'/'RISK_BUDGET_BY_YEAR.csv')
p=pd.read_csv(root/'derived'/'RISK_BUDGET_LAG_PLACEBO.csv')

# Two separate figures: no subplots. Let matplotlib select its default palette.
h=[1,3,5]
fig,ax=plt.subplots(figsize=(8,4.8))
ax.plot(h,[8.00,6.19,7.69],marker='o',linewidth=2,label='Stage32: magnitude MSE vs calibrated Vol20')
ax.plot(h,[a[(a.horizon==i)&(a.comparator=='cal_vol20')].iloc[0].relative_risk_tracking_improvement*100 for i in h],marker='s',linewidth=2,label='Stage33: risk-budget MSE vs calibrated Vol20')
ax.axhline(0,linestyle='--',linewidth=.8)
ax.set(xticks=h,xlabel='Forecast horizon (trading sessions)',ylabel='Relative MSE reduction (%)',title='RIFT-135: stronger risk forecast to downstream risk utility')
ax.grid(True,alpha=.25);ax.legend(fontsize=8);fig.tight_layout();fig.savefig(root/'charts'/'RIFT135_RISK_PROGRESS_v039.png',dpi=165);plt.close(fig)

r=a[a.comparator=='cal_vol20'].sort_values('horizon');fig,ax=plt.subplots(figsize=(8,4.8));
ax.plot(r.horizon,100*r.relative_risk_tracking_improvement,marker='o',linewidth=2,label='Risk-budget MSE improvement')
ax.plot(r.horizon,100*(r.exposure_ratio-1),marker='s',linewidth=2,label='Relative average capital exposure change')
ax.axhline(0,linestyle='--',linewidth=.8);ax.axhline(-2,linestyle=':',linewidth=.8,label='Fairness minimum (-2%)')
ax.set(xticks=h,xlabel='Forecast horizon (trading sessions)',ylabel='Percent (%)',title='Stage33: apparent tracking gain vs lower capital exposure')
ax.grid(True,alpha=.25);ax.legend(fontsize=8);fig.tight_layout();fig.savefig(root/'charts'/'RIFT135_EXPOSURE_TRADEOFF_v039.png',dpi=165);plt.close(fig)

fmt=lambda x:f'{x:.2f}'
row_table=[]
for _,t in a.iterrows():
    yy=[t[f'relative_improvement_{year}'] for year in (2022,2023,2024)]
    row_table.append(f"| {int(t.horizon)} | {t.comparator} | {100*t.relative_risk_tracking_improvement:+.2f}% | {t.q_BH_6:.4g} | {100*(t.exposure_ratio-1):+.2f}% | {' / '.join(f'{100*x:+.1f}%' for x in yy)} | {'PASS' if t.promote_budget_candidate else 'NOT PROMOTED'} |")
prereg_sha='ec40106a05c7581645dd49641b29142fbc167527c24cc1b7665f4edaf7ff3a8a'
report=f'''# RIFT-135 — گزارش Stage33 / Master v0.39 — ۲۷ اکتبر ۲۰۲۶

## سؤال کاربر و هدف
کاربر خواست روند پژوهش را در نمودار ببیند، علت کشف نتیجه مثبت را درک کند، آموخته‌ها را دائماً حفظ کنیم و همان نوبت گام بعد را هم اجرا کنیم. Stage33 یک آزمایش مستقل **کاربرد پیش‌بینی نوسان در بودجه ریسک** است؛ این مرحله الگوی معامله سودآور یا توصیه به اجرای زنده نیست.

## خط زمانی واقعی، نه تبلیغاتی
- **v0.37 Stage31**: ۱۲ آزمون اصلی جهت/رتبه‌بندی و انتخاب سهم روی داده بازار واقعی ۲۰۲۰–۲۰۲۴؛ ۰ مورد معنی‌دار پس از FDR (q≈0.973). نتیجه: قیمت تنها آلفای ثابت نشان نداد.
- **v0.38 Stage32**: مسئله از پیش‌بینی علامت/برنده به پیش‌بینی `abs(close[t+h]/open[t+1] - 1)` تغییر کرد؛ Ridge با Vol20 + Range5 + هویت نماد آموزش دید. OOS توسعه ۲۰۲۲–۲۰۲۴، افق ۱/۳/۵. کاهش MSE در برابر میانگین ثابت هر نماد: **۸٫۸۵٪، ۶٫۶۵٪، ۵٫۶۵٪** و در برابر Vol20 کالیبره شده از Train: **۸٫۰۰٪، ۶٫۱۹٪، ۷٫۶۹٪**؛ با کنترل BH. نتیجه: پیش‌بینی مقدار نوسان آسان‌تر و مفیدتر از پیش‌بینی جهت بود، اما سود معاملاتی ثابت نشد.
- **v0.39 Stage33 (این اجرا)**: با ۲۴٬۵۵۲ پیش‌بینی Stage32 که Hash آنها با Master تطبیق داده شد، کاربرد عملی همان پیش‌بینی در اندازه‌گذاری موقعیت ثابت‌شده را بررسی کردیم؛ **۰ از ۶ مقایسه از همه شروط Promote عبور کرد**، هرچند بخش مهمی از بهبود میانگین‌های خام آماری است.

## ثبت از پیش و منشأ دقیق
- ID: `RIFT135-DEV-20261027-05`، پیش‌ثبت قبل از امتیازدهی با SHA-256 `{prereg_sha}`.
- منبع یگانه `08_DERIVED/STAGE32/DYNAMIC_BENCHMARK_PREDICTIONS.csv` در Master v0.38، SHA256 `17c25e95649e03c2469b37eda5bf885ded132664354e9b109362d129901ae478`.
- مجموع ۲۴٬۵۵۲ رکورد پیش‌بینی توسعه، ۱۱ نماد، سال‌های ۲۰۲۲، ۲۰۲۳، ۲۰۲۴. هیچ فایل خام قیمت ۲۰۲۵+ یا مقدار ALFRED خوانده نشد.
- وزن فرضی بودجه ریسک پیش‌ثبت شده: `w = clip(0.015 * sqrt(h) / max(predicted_abs, 0.002), 0.5, 1.5)`؛ هدف، نزدیک‌ماندن `w * abs(realized_return)` به `0.015*sqrt(h)` است.
- Ridge در برابر دو Baseline قدرتمند `cal_vol20` و `cal_range5`، ۶ آزمون جفت‌شده در افق ۱/۳/۵، HAC10 روی میانگین روزانه و BH/FDR پنج درصد روی هر ۶ مقایسه.
- شرط ارتقا علاوه بر q<0.05: **بهبود مثبت در هر سه سال** و مواجهه متوسط سرمایه Ridge دست‌کم ۹۸٪ مواجهه روش مقایسه؛ این شرط قبل از دیدن نتایج تعریف شد.

## جدول کامل نتایج اصلی

| افق | Baseline | کاهش MSE خطای ریسک | q-BH6 | تفاوت میانگین مواجهه سرمایه | ۲۰۲۲ / ۲۰۲۳ / ۲۰۲۴ | تصمیم |
|---|---|---:|---:|---:|---|---|
{chr(10).join(row_table)}

### تفسیر
- در مقابل `cal_vol20` خطای ردیابی بودجه ریسک با Ridge به‌ترتیب **۱۰٫۴۷٪، ۱۹٫۳۸٪ و ۲۲٫۹۶٪ کمتر** شد و qهای ۶‌آزمونی معنی‌دارند.
- اما مواجهه متوسط سرمایه Ridge نسبت به Vol20 به‌ترتیب **۲٫۰۲٪، ۴٫۸۲٪ و ۵٫۶۲٪ کمتر** است؛ در نتیجه شرط انصاف ۹۸٪ را در هر سه افق رد کرد. برای یک روز علاوه بر آن سال ۲۰۲۲ منفی بود.
- مقابل `cal_range5` بهبود تجمیعی به‌ترتیب **۳٫۴۹٪، ۷٫۳۶٪، ۸٫۰۳٪** است ولی در همه سه افق سال ۲۰۲۲ نتیجه **منفی** است؛ افق‌های سه و پنج مواجهه کمتر از حد مجاز دارند.
- بنابراین **۶/۶ مقایسه q<۰٫۰۵ دارند اما ۰/۶ قابل ارتقا** است. این جمله را نباید به «ریسک مدل اثبات شد» یا «مدل به معامله آماده است» تعبیر کرد.
- در آزمون *lag placebo* (استفاده از پیش‌بینی Ridge بیست جلسه قبل به‌جای امروز)، Ridge امروز نسبت به پیش‌بینی ۲۰جلسه قدیمی خطای ردیابی کمتری نشان داد: ۶٫۱۰٪، ۵٫۱۶٪، ۴٫۷۳٪، ولی این شاخص ثانویه، انتخاب مدل را تغییر نمی‌دهد.
- همه بررسی‌ها بر پایه OHLC proxy، بدون اسپرد/اسلیپیج/سود نقدی و بدون استراتژی جهت‌دار اجرا شده‌اند. تعداد پیش‌بینی‌ها، تعداد نمونه‌های مستقل آماری نیست؛ معیار مقایسه روی روز خوشه‌بندی شده است.

## چرا به موفقیت Stage32 رسیدیم؟
پیش‌بینی **علامت یک حرکت** در بازار تحت تأثیر نویز و شوک است. اما شدت حرکت اغلب از خوشه‌بندی نوسان تبعیت می‌کند: بازاری که در بیست جلسه اخیر پرنوسان بوده، ممکن است در آینده نزدیک هم پرنوسان بماند. `Vol20` و `Range5` دو نمای متفاوت از همین حالت‌اند. Ridge با ترکیب و کالیبراسیون آموزش‌محور، انحراف پیش‌بینی قدر مطلق حرکت آتی را کاهش داد. این توضیح مکانیسم محتمل است، نه ادعای اثبات علیت؛ تنها شواهد عددی، خطاهای ثبت‌شده در توسعه است.

## آموخته‌های دائمی و مسأله بعدی
در `LEARNINGS_FA.md`، `DECISION_LOG.yaml`، Rules دوگانه، ADR و RFC، هم نتایج موفق و هم منفی ذخیره شدند. برای برنامه بعد، از قاعده «معیار بهبود واقعی = ریسک کمتر بدون پنهان‌کردن مواجهه سرمایه» استفاده می‌کنیم.

**گیت بعدی:** تعریف پیش از آزمون قفل ۲۰۲۵+؛ کاربر باید صریحاً Unlock مستقل را تأیید کند؛ نتایج توسعه گذشته دیگر داده تأیید مستقل نیستند. تأمین Bid/Ask و Total Return/Dividends و رویدادهای اقتصادی PIT نیز مستقل ادامه یابد. `NO-GO` برای معامله واقعی و عدم ادعای Alpha حفظ می‌شود.

## بازیابی و کنترل
فایل‌های `RISK_BUDGET_PRIMARY_SCORECARD.csv`, `RISK_BUDGET_BY_YEAR.csv`, `RISK_BUDGET_LAG_PLACEBO.csv`, `RISK_FORECAST_CALIBRATION_QUINTILES.csv`, `RISK_BUDGET_LEDGER.csv` و `EXECUTION_RECEIPT.json` خروجی همین اجرای واقعی هستند. فایل‌های اصلی Master v0.38 بدون تغییر در v0.39 حفظ می‌شوند. برای بازتولید، `REPRODUCE.md` را بخوانید.
'''
(root/'research'/'REPORT_FA.md').write_text(report)
(root/'research'/'CURRENT_RELEASE_FA.md').write_text('# RIFT-135 v0.39 — CURRENT RELEASE\n\n'+report)
print('report bytes', (root/'research'/'REPORT_FA.md').stat().st_size)
