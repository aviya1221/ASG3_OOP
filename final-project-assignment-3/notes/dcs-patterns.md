<div dir="rtl">

# הדפוסים, ולמה הם קורים (S34)

**מצב: ממתין לאישור.** התוצאות עצמן נמצאות ב-[dcs-results.md](dcs-results.md) ולא השתנו. כאן מוסבר למה הן כאלה. הגרפים: `python charts_dcs.py`. הטבלאות: `python why.py report`. מינוס = השיטה שלנו מהירה יותר.

## בקצרה
1. **אנחנו מנצחים כי אנחנו משאירים למעליות פחות מסלול**, ולכן הנוסע הבא מחכה פחות.
2. **אנחנו מפסידים כשהבניין בדיוק מתמלא בבוקר**, כי המחיר שלנו גדל עם התור ונעשה גבוה מדי.
3. **כשמגבילים את המחיר, ההפסד נעלם:** בבוקר מעל עומס 100%, ‎+9.7% הופך ל-‎-1.9%.

## 1. איפה כל שיטה מהירה יותר

![מפה של 360 התרחישים](../charts/dcs-map.png)

כחול = אנחנו מהירים יותר, כתום = DCS מהירה יותר. מספר כתוב רק במקום שבו הפסדנו.

- **צהריים וערב:** ניצחון בכל 240 התרחישים.
- **היתרון גדל עם הבניין** (עד עומס 100%): עם יותר מעליות יש יותר אפשרויות, והשיטות חלוקות ביותר בחירות: 19% מהבחירות עם 3 מעליות, 31% עם 8 (עומס 70% ו-100%).
- **ההפסד יושב בנקודה שבה הבניין מתמלא, ולא בעומס קבוע.** דוגמה בבניין של 10 קומות: עם 4 מעליות ההפסד הוא ב-115% (‎+30%) ונעלם ב-130% (‎-1%). עם 8 מעליות עוד מנצחים ב-115% (‎-3%), וההפסד מגיע ב-130% (‎+67%). הרבה אחרי הנקודה הזאת שתי השיטות תקועות וההפרש נעלם.

> **Caption:** Difference in mean RT900 between our method (load price 0.15) and DCS in the 360 scenarios of the check, 20 runs each. Blue: our method is faster. Orange: DCS is faster; only these cells carry their value in percent. Beyond 30 % the colour no longer changes.

## 2. ההשפעה של המשקל

![ההפרש מול DCS לפי מחיר העומס](../charts/dcs-weight.png)

הנקודה מסמנת את המחיר הטוב ביותר בכל עומס. הנתונים הם משלב החיפוש, הציר האופקי לא בקנה מידה, וקווים שיוצאים מהמסגרת ממשיכים לעלות.

| המחיר הטוב ביותר בעומס | 50% | 70% | 85% | 100% | 115% | 130% |
|---|---|---|---|---|---|---|
| **בוקר** | 0.5 | 0.25 | 0.25 | 0.1 | 0.05 | 0.02 |
| **צהריים** | 0.5 | 0.5 | 0.5 | 0.25 | 0.25 | 0.15 |
| **ערב** | 0.25 | 0.25 | 0.25 | 0.25 | 0.25 | 0.15 |

- **מחיר קטן תמיד עוזר.** 0.02 ו-0.05 מהירים מ-DCS בממוצע בכל 18 השילובים של תנועה ועומס.
- **בבוקר המחיר הנכון יורד מהר כשהעומס עולה.** בצהריים ובערב הוא יורד הרבה פחות.
- **טעות כלפי מעלה יקרה מטעות כלפי מטה.** מחיר נמוך מדי מקטין את הרווח, ומחיר גבוה מדי הופך אותו להפסד גדול.

> **Caption:** Effect of the load price: difference in mean RT900 against DCS, mean of the 20 buildings, for six loads (search passengers, 20 runs per scenario). The dot marks the best price at each load. The horizontal axis is not to scale, and lines that leave the frame continue upwards.

## 3. למה אנחנו מהירים יותר

![מה משתנה בבחירה אחת](../charts/dcs-gain.png)

בכל בחירה חישבנו מה כל שיטה הייתה בוחרת **באותו מצב בדיוק**. בעומס 100% הן חלוקות ב-23% עד 40% מהבחירות. כשהן חלוקות, אצלנו:

- הנוסע החדש נאסף 25 שניות מוקדם יותר.
- המסלול של המעלית מתארך ב-31 שניות פחות, כי היא מוסיפה בערך עצירה אחת חדשה במקום שתיים.
- **המחיר:** שאר הנוסעים של המעלית מתעכבים, כולם יחד, ב-24 שניות יותר.

לכן כשהנוסע הבא מזמין, נשאר לכל מעלית מסלול קצר ב-13% עד 16%, והיא מתפנה אליו מוקדם יותר. DCS לא יכולה לראות את הרווח הזה, כי היא סופרת רק נוסעים שכבר הזמינו.

> **Caption:** Why our method is faster, at load 100 %. Left: both methods choose a car in the same situation; where the choices differ, the bars show the planned effect of our choice relative to that of DCS (mean of the three traffic patterns). Right: time until a car finishes its present route when a new passenger calls. Mean of the 20 buildings.

## 4. למה אנחנו מפסידים בבוקר עמוס

![המחיר, קומות היעד והזמן בבוקר](../charts/dcs-loss.png)

1. **המחיר גדל עם התור.** הוא תלוי במספר האנשים במערכת. בעומס 100% שנייה של מסלול עולה 1.2, ובעומס 130% היא עולה 4.9.
2. **מחיר גבוה מערבב קומות.** מעליות שיוצאות מהלובי מקבלות 6% עד 7% יותר קומות יעד, ולכן הסבב מתארך.
3. **ליד הגבול זה מספיק.** בעומס 115% יש 3.6% פחות יציאות מהלובי, והתור מתחיל לגדול.

**שני ניסויים שמבודדים את הסיבה** (בוקר, כל 20 הבניינים):

- **הגבלנו את המחיר:** מספר האנשים למעלית נספר רק עד חצי מהמקומות בה. ההפסד מעל 100% נעלם: ‎+9.7% הופך ל-‎-1.9% (רווח סמך ‎-2.7% עד ‎-1.0%).
- **קבענו מחיר אחיד לשנייה** בעומס 130%:

| מחיר לשנייה (`mu`) | 0.5 | 1 | 2 | 4 | 8 |
|---|---|---|---|---|---|
| מול DCS | ‎-4.0% | ‎+0.5% | ‎+18.4% | ‎+42.8% | ‎+52.1% |

כלומר הבעיה היא לא עצם המחיר, אלא **הגובה** שאליו הוא מגיע. בערך עד 1 הוא לא מזיק, ומ-2 הוא מזיק מאוד.

> **Caption:** Why our method loses in overloaded morning traffic (mean of the 20 buildings, 10 runs per scenario). The price of one second of route time, mu, grows with the queue. Cars then leave the lobby with more target floors, and near the capacity limit the time to destination rises. With an upper limit on the price the loss disappears.

## 5. התחזיות שנרשמו לפני ההרצה
**כל שבע התקיימו** (סעיף 11 ב-[פרוטוקול](../PROTOCOL-DCS.md)), על נוסעים חדשים.

| # | התחזית | מה נמדד |
|---|---|---|
| 1 | הגבול מבטל את ההפסד בבוקר מעל 100% | ‎+9.7% מול ‎-1.9% |
| 2 | עד 100% הוא משנה פחות מנקודה | ‎-0.2, ‎+0.3, ‎+0.2 נקודות |
| 3 | בצהריים ובערב מעל 100% הוא עולה בזמן | ‎+1.3 נקודות (הניצחון קטן, לא נעלם) |
| 4 | מחיר קבוע נמוך עוזר, גבוה מזיק | הטבלה למעלה |
| 5 | קומות ליציאה: DCS, עם גבול, שלנו | 7.24, ‏7.36, ‏7.64 |
| 6 | ההבדלים בבחירה בודדת | אותו סימן בכל 9 השילובים |
| 7 | פחות מסלול נשאר, חוץ מבבוקר ב-130% | בכל 9 השילובים |

**נראה רק אחרי התוצאות, ולכן לא אומת כתחזית:** ההפסד בנקודה שבה הבניין מתמלא (נראה גם בחיפוש וגם באימות), המחיר הטוב ביותר בכל עומס (חיפוש בלבד), והקשר בין מספר המעליות למספר הבחירות השונות.

**בדיקה נוספת:** התוצאה הראשית חזרה גם על הנוסעים האלה: ‎-5.15%, ‏330 מתוך 360. חישוב נפרד מהקבצים הגולמיים, בלי הקוד של `why.py`, נתן אותם מספרים.

## 6. החלטה פתוחה: מה עושים עם הגבול?
עם הגבול השיטה מהירה מ-DCS ב-6.1% במקום 5.2%, מנצחת ב-349 תרחישים מתוך 360, וההפסד הגדול ביותר הוא 6% במקום 60% (על אותם נוסעים).

- **אפשרות א (מומלצת): להשאיר את השיטה כמו שהיא** ולהציג את הגבול במאמר כהסבר וכשיפור אפשרי. התוצאה הראשית נקבעה לפי כללים שנכתבו מראש, וכך היא נשארת.
- **אפשרות ב: להפוך את הגבול לחלק מהשיטה.** התוצאה טובה יותר, אבל הוא נולד מתוך ההפסדים שראינו. צריך פרוטוקול חדש, חיפוש של הגבול והמחיר יחד ואימות חדש, וגם להוסיף אותו ל-ESP32.

## מה אסור לטעון
- לא "‎-6.1% היא התוצאה שלנו": השיטה עם הגבול לא הייתה חלק מההשוואה שנקבעה מראש.
- לא "חצי מעלית הוא הגבול הטוב ביותר": הוא נבחר כדי לבודד את הסיבה. על נוסעי החיפוש נוסו עוד שלושה גבולות.
- השניות של חלק 3 (השמאלי בגרף) הן **תכנון ברגע הבחירה**, לא זמנים שקרו בפועל, והן מחזרה אחת לכל תרחיש.
- לא "גילינו שקיבוץ קומות מגדיל קיבולת בבוקר": זה ידוע. החידוש הוא המדידה של המחיר ומתי הוא מזיק.

## נוסח למאמר

> The load price makes a car's present route count for passengers who have not called yet. When both methods chose a car in the same situation at a load of 100 %, they disagreed in 23 to 40 % of the choices. Our choice then extended the car's route by 31 s less and picked up the new passenger 25 s sooner, at the cost of 24 s of additional delay shared by the car's other passengers. As a result, the cars had 13 to 16 % less route left when the next passenger called.
>
> The same term explains the losses. The price of one second grows with the number of people in the system, and in overloaded up-peak traffic it rises from about 1 to 5. Cars then leave the lobby with 6 to 7 % more target floors, and near the capacity limit the queue starts to grow. An upper limit on the price removed this loss: above a load of 100 % the difference to DCS changed from +9.7 % to -1.9 %, while below it the results changed by less than one percentage point. We designed this experiment after we had seen the losses, but wrote down its expected outcome before running it on new passengers. The limit is therefore an explanation and a possible improvement, not part of the method that we compared.

</div>
