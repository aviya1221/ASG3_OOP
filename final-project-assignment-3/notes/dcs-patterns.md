<div dir="rtl">

# הדפוסים, ולמה הם קורים (S34)

**מצב: תוקן לפי ההערות מ-29.12, ממתין לאישור.** התוצאות עצמן נמצאות ב-[dcs-results.md](dcs-results.md) ולא השתנו. כאן מוסבר למה הן כאלה. איך כל שיטה בוחרת מעלית: [method-explained.md](method-explained.md). מינוס = השיטה שלנו מהירה יותר.

הגרפים: `python charts_dcs.py`. הטבלאות: `python why.py report` ו-`python lessons.py report`.

## בקצרה
1. **אנחנו מנצחים כי אנחנו מצרפים נוסע לסבב שכבר מתוכנן, במקום לפתוח בשבילו סבב חדש.** כך נשארת מעלית פנויה לנוסע הבא.
2. **אנחנו מפסידים כשהבניין מתמלא בבוקר.** המעליות כבר מלאות, ולכן צירוף רק מוסיף עצירות. הסבב מתארך והתור גדל.
3. **מה שגורם להפסד הוא מחיר שגדל עם התור.** כשמגבילים אותו, ‎+9.7% הופך ל-‎-1.9% (בוקר, מעל עומס 100%).

## מהו "עומס 100%", ומאיפה הוא
**ששת העומסים (50% עד 130%) הם בדיוק הרשימה של המאמר**, וגם ההגדרה שלו. לא הוספנו עומסים.

- **100%** = כמה אנשים המעליות יכולות להעלות מהלובי ב-5 דקות לפי חישוב מקובל, כשכל מעלית יוצאת מלאה. בבניין של 10 קומות ו-3 מעליות אלה 75 אנשים ב-5 דקות.
- **130%** באותו בניין = 97 אנשים ב-5 דקות.
- **100% הוא נקודת ייחוס, לא גבול.** כך כותב גם המאמר. השיטות האלה מקבצות אנשים לפי יעד, ולכן הן מחזיקות גם מעט מעל 100%. בצהריים הן מחזיקות גם ב-130%, כי אנשים נוסעים בשני הכיוונים.
- **למה לבדוק מעל 100%:** כדי לראות מה קורה בשעת שיא. המאמר מזהיר שמעל 100%, בביקוש קבוע, התור גדל לאורך הריצה, ולכן המספרים מתאימים רק ל-55 הדקות שנמדדו. גם אצלנו נמדדות אותן 55 דקות.

## 1. איפה כל שיטה מהירה יותר

![מפה של 360 התרחישים](../charts/dcs-map.png)

**איך קוראים:** כל משבצת היא בניין אחד בעומס אחד. המספר הוא ההפרש באחוזים, והצבע רק מדגיש אותו. כחול ומינוס = אנחנו מהירים יותר, כתום ופלוס = DCS מהירה יותר.

- **צהריים וערב:** ניצחון בכל 240 התרחישים.
- **היתרון גדל עם הבניין** (עד עומס 100%): עם יותר מעליות יש יותר אפשרויות, והשיטות חלוקות ביותר בחירות: 19% מהבחירות עם 3 מעליות, 31% עם 8 (עומס 70% ו-100%).
- **ההפסד יושב בנקודה שבה הבניין מתמלא, ולא בעומס קבוע.** בבניין של 10 קומות עם 4 מעליות הוא ב-115% (‎+30%) ונעלם ב-130% (‎-1%). עם 8 מעליות עוד מנצחים ב-115% (‎-3%), וההפסד מגיע ב-130% (‎+67%). הרבה אחרי הנקודה הזאת שתי השיטות תקועות וההפרש נעלם.

> **Caption:** Difference in mean RT900 between our method (load price 0.15) and DCS, in percent, for the 360 scenarios of the check (20 runs each). Each cell is one building at one load. Minus and blue: our method is faster. Plus and orange: DCS is faster. The values are rounded; the color of a 0 shows which method is slightly ahead.

## 2. ההשפעה של המשקל

![ההפרש מול DCS לפי מחיר העומס](../charts/dcs-weight.png)

הנקודה מסמנת את המחיר הטוב ביותר בכל עומס. הנתונים הם משלב החיפוש, הציר האופקי לא בקנה מידה, וקווים שיוצאים מהמסגרת ממשיכים לעלות.

| המחיר הטוב ביותר בעומס | 50% | 70% | 85% | 100% | 115% | 130% |
|---|---|---|---|---|---|---|
| **בוקר** | 0.5 | 0.25 | 0.25 | 0.1 | 0.05 | 0.02 |
| **צהריים** | 0.5 | 0.5 | 0.5 | 0.25 | 0.25 | 0.15 |
| **ערב** | 0.25 | 0.25 | 0.25 | 0.25 | 0.25 | 0.15 |

- **בבוקר המחיר הנכון יורד מהר כשהעומס עולה.** בצהריים ובערב הוא יורד הרבה פחות.
- **טעות כלפי מעלה יקרה מטעות כלפי מטה.** מחיר נמוך מדי מקטין את הרווח, ומחיר גבוה מדי הופך אותו להפסד גדול.

> **Caption:** Effect of the load price: difference in mean RT900 against DCS, mean of the 20 buildings, for six loads (search passengers, 20 runs per scenario). The dot marks the best price at each load. The horizontal axis is not to scale, and lines that leave the frame continue upwards.

## 3. למה אנחנו מהירים יותר

### צעד א: בחירה אחת
![הבחירה: המסלול של כל מעלית והציון שלה](../charts/dcs-example.png)

נוסע בלובי רוצה לקומה 3. מעלית A כבר בדרך ללובי לאסוף שני אנשים. מעלית B עומדת להתפנות.

- **DCS שולחת את B**, כי שם הנוסע לא מפריע לאף אחד. אבל B תהיה תפוסה 44 שניות יותר, בשביל אדם אחד.
- **אנחנו מצרפים אותו ל-A.** היא תפוסה רק 9.5 שניות יותר, ו-B נשארת פנויה.

החישוב המלא: [method-explained.md](method-explained.md).

### צעד ב: זה מה שקורה כמעט תמיד
בדקנו מה כל שיטה הייתה בוחרת **באותו מצב בדיוק**, לנוסעים שמחכים בלובי בבוקר, בעומס 100%. הן חלוקות ב-39% מהבחירות. כשהן חלוקות:

| | DCS | שלנו |
|---|---|---|
| פותחת סבב חדש מהלובי | **88%** | 5% |
| מצרפת לסבב שכבר עוצר בקומה של הנוסע | 0% | 27% |
| מצרפת לסבב ומוסיפה לו קומה | 12% | **67%** |

### צעד ג: מה זה נותן
![מה משתנה בבחירה אחת](../charts/dcs-gain.png)

הממוצע בעומס 100%, בכל סוגי התנועה, כשהשיטות חלוקות:

- הנוסע החדש נאסף 25 שניות מוקדם יותר.
- המסלול של המעלית מתארך ב-31 שניות פחות.
- **המחיר:** שאר הנוסעים של המעלית מתעכבים, כולם יחד, ב-24 שניות יותר.

### צעד ד: מי מרוויח
**הנוסע הבא.** כשהוא מקיש, לכל מעלית נשאר מסלול קצר ב-13% עד 16%, והיא מתפנה אליו מוקדם יותר. לכן ההמתנה מתקצרת. הנסיעה מתארכת מעט, כי יש יותר עצירות בדרך.

> **Caption:** Why our method is faster, at load 100 %. Left: both methods choose a car in the same situation; where the choices differ, the bars show the planned effect of our choice relative to that of DCS (mean of the three traffic patterns). Right: time until a car finishes its present route when a new passenger calls. Mean of the 20 buildings.

## 4. למה אנחנו מפסידים בבוקר עמוס

**הרעיון במשפט אחד:** לצרף נוסע לסבב קיים עוזר כל עוד יש במעלית מקום. כשכל המעליות יוצאות מלאות, זה כבר לא מעביר יותר אנשים, אלא רק מוסיף עצירות.

### צעד א: בניין אחד לאורך השעה
זה ההפסד הגדול ביותר שלנו: 10 קומות, 8 מעליות, בוקר, עומס 130% (ממוצע של 10 ריצות).

![בניין אחד לאורך השעה](../charts/dcs-queue.png)

1. **מגיעים יותר אנשים ממה שהמעליות מעבירות.** התור גדל בשתי השיטות.
2. **המחיר שלנו גדל איתו**, כי הוא תלוי במספר האנשים: מ-1.0 אחרי 5 דקות ל-4.1 בסוף השעה.
3. **סבב חדש נעשה יקר מדי.** לכן נוסעים מצורפים לסבבים קיימים גם כשהם מוסיפים להם קומה: בממוצע 4.4 קומות יעד בכל יציאה, מול 3.6 ב-DCS.
4. **כל סבב נמשך כ-6 שניות יותר**, בגלל העצירות הנוספות.
5. **פחות סבבים, תור ארוך יותר, מחיר גבוה עוד יותר.** וחוזרים ל-2.

### צעד ב: החשבון
| באותו בניין, מדקה 5 עד 60 | DCS | שלנו |
|---|---|---|
| יציאות מהלובי | 243 | 230 |
| אנשים בכל יציאה (מתוך 10 מקומות) | 9.7 | 10.0 |
| **אנשים שיצאו מהלובי** | **2,360** | **2,290** |
| מחכים בסוף השעה | 102 | 171 |

70 אנשים פחות יצאו מהלובי, ו-69 אנשים יותר מחכים בסוף. המעליות כמעט מלאות בשתי השיטות, ולכן מה שקובע הוא **מספר הסבבים**.

**ולמה זה לא קורה בעומס 100%?** באותו בניין יוצאים אז רק 6.9 אנשים בכל סבב. יש מקום, ולכן הצירוף חוסך סבבים בלי ליצור תור.

### צעד ג: אותו דבר ב-20 הבניינים
![המחיר, קומות היעד והזמן בבוקר](../charts/dcs-loss.png)

בעומס 100% שנייה של מסלול עולה 1.2, ובעומס 130% היא עולה 4.9. מעל 100% יש 6% עד 7% יותר קומות יעד בכל יציאה. בעומס 115% יש 3.6% פחות יציאות מהלובי.

### צעד ד: איך אנחנו יודעים שהמחיר הוא הסיבה
שינינו **רק אותו** והשארנו את כל השאר (בוקר, כל 20 הבניינים):

- **הגבלנו את המחיר:** מספר האנשים למעלית נספר רק עד חצי מהמקומות בה. ההפסד מעל 100% נעלם: ‎+9.7% הופך ל-‎-1.9% (רווח סמך ‎-2.7% עד ‎-1.0%).
- **קבענו מחיר אחיד לשנייה** בעומס 130%:

| מחיר לשנייה (`mu`) | 0.5 | 1 | 2 | 4 | 8 |
|---|---|---|---|---|---|
| מול DCS | ‎-4.0% | ‎+0.5% | ‎+18.4% | ‎+42.8% | ‎+52.1% |

כלומר הבעיה היא לא עצם המחיר, אלא **הגובה** שאליו הוא מגיע.

**ולמה לא בצהריים ובערב?** בערב כמעט כולם נוסעים ללובי, ולכן צירוף נוסע לא מוסיף קומת יעד. זה ההסבר הסביר בעינינו, אבל לא בדקנו אותו בניסוי נפרד.

> **Caption (one building):** The largest loss, over the hour: 10 floors, 8 cars, morning traffic at 130 % load, mean of 10 runs. The queue raises the price of a second (1). Cars then leave the lobby with more target floors (2), the rounds take longer, and the queue grows faster (3). With an upper limit on the price this does not happen.

> **Caption (all buildings):** Why our method loses in overloaded morning traffic (mean of the 20 buildings, 10 runs per scenario). The price of one second of route time, mu, grows with the queue. Cars then leave the lobby with more target floors, and near the capacity limit the time to destination rises. With an upper limit on the price the loss disappears.

## 5. מה חזר בכל התרחישים, ולאן זה מכוון
**החלק הזה מיועד לפרק הסיכום של המאמר.** הכול כאן נראה אחרי התוצאות. הוא מציע מה לבדוק הלאה, והוא לא הוכחה.

### החוקיות

| # | מה חזר | המספרים |
|---|---|---|
| 1 | **מחיר קטן כמעט תמיד עוזר** | מחיר 0.05 מהיר מ-DCS ב-359 מתוך 360 תרחישים, וההפסד היחיד הוא 1% |
| 2 | **ההמתנה מתקצרת והנסיעה מתארכת מעט** (עד עומס 100%) | המתנה קצרה יותר ב-240 מתוך 240, נסיעה ארוכה יותר ב-232 |
| 3 | **ככל שהעומס עולה, מחיר העומס הנכון יורד** | ב-53 מתוך 60 צירופים של בניין ותנועה |
| 4 | **בבוקר, המחיר הנכון של שנייה (`mu`) כמעט לא משתנה** | בין 0.6 ל-1.4 בכל העומסים, ואצלנו הוא מטפס עד 4.9. בצהריים ובערב הוא כן עולה, עד 2 או 3 |
| 5 | **ההפסד מתחיל כש-DCS עצמה מתחילה להיתקע** (בוקר) | כל עוד הזמן שלה קטן מפי 1.5 מהזמן בעומס 50%: 0 הפסדים מתוך 46. בין פי 2 לפי 5: ‏17 מתוך 26 |
| 6 | **סוג התנועה והעומס קובעים את המחיר, ולא הבניין** | הטבלה הבאה |

**מה צריך לדעת כדי לבחור מחיר טוב?** בחרנו את המחיר על חצי מהריצות ומדדנו על החצי השני:

| המחיר נבחר לפי | ההפרש הממוצע מול DCS | ההפסד הגדול ביותר |
|---|---|---|
| מחיר אחד לכולם (השיטה שלנו) | ‎-5.1% | ‎+84% |
| הבניין | ‎-5.4% | ‎+35% |
| העומס | ‎-7.0% | ‎+10% |
| סוג התנועה | ‎-7.1% | ‎+4% |
| **סוג התנועה והעומס** | **‎-8.2%** | **‎+3%** |
| הכול, כולל הבניין | ‎-8.2% | ‎+3% |

כשיודעים את סוג התנועה ואת העומס, הבניין לא מוסיף כמעט כלום. (המספרים כאן הם מנוסעי החיפוש, ולכן ההפסד הגדול ביותר שונה מזה של האימות.)

### הכיוונים לשיפור
1. **להגביל את המחיר** (מחוקיות 4), כנראה בגבול נמוך יותר בבוקר. זה הכיוון היחיד שכבר ניסינו, עם גבול אחד לכולם: ‎-6.1% במקום ‎-5.2%, ניצחון ב-349 תרחישים מתוך 360, וההפסד הגדול ביותר 6% במקום 60%, על אותם נוסעים.
2. **לזהות את סוג התנועה והעומס תוך כדי עבודה ולהתאים את המחיר** (מחוקיות 3 ו-6). המערכת רואה מאיפה מזמינים וכמה אנשים מחכים, ולכן זה אפשרי. התקרה לפי הטבלה היא בערך ‎-8%, כשהתנועה ידועה מראש וקבועה.
3. **לזהות שהמעליות יוצאות מלאות, ואז לקבץ לפי קומות** (מחוקיות 5). כשאין מקום פנוי, כדאי להפחית קומות יעד בכל סבב ולא מספר סבבים. את זה עוד לא ניסינו.

## 6. התחזיות שנרשמו לפני ההרצה
**כל שבע התקיימו** (סעיף 11 ב-[פרוטוקול](../PROTOCOL-DCS.md)), על נוסעים חדשים.

| # | התחזית | מה נמדד |
|---|---|---|
| 1 | הגבול מבטל את ההפסד בבוקר מעל 100% | ‎+9.7% מול ‎-1.9% |
| 2 | עד 100% הוא משנה פחות מנקודה | ‎-0.2, ‎+0.3, ‎+0.2 נקודות |
| 3 | בצהריים ובערב מעל 100% הוא עולה בזמן | ‎+1.3 נקודות (הניצחון קטן, לא נעלם) |
| 4 | מחיר קבוע נמוך עוזר, גבוה מזיק | הטבלה בחלק 4 |
| 5 | קומות ליציאה: DCS, עם גבול, שלנו | 7.24, ‏7.36, ‏7.64 |
| 6 | ההבדלים בבחירה בודדת | אותו סימן בכל 9 השילובים |
| 7 | פחות מסלול נשאר, חוץ מבבוקר ב-130% | בכל 9 השילובים |

**נראה רק אחרי התוצאות, ולכן לא אומת כתחזית:** ההפסד בנקודה שבה הבניין מתמלא, המחיר הטוב ביותר בכל עומס, הקשר בין מספר המעליות למספר הבחירות השונות, הטבלה "פותחת סבב חדש" בחלק 3, הבניין היחיד בחלק 4, וכל חלק 5.

**בדיקה נוספת:** התוצאה הראשית חזרה גם על הנוסעים האלה: ‎-5.15%, ‏330 מתוך 360. חישוב נפרד מהקבצים הגולמיים, בלי הקוד של `why.py`, נתן אותם מספרים.

## 7. מה עושים עם הגבול: הוחלט (29.12.2026)
**השיטה נשארת כמו שהיא.** הגבול מופיע במאמר כהסבר להפסד, ובסיכום ככיוון למחשבה. הוא לא הופך לחלק מהשיטה, כי הוא נולד מתוך ההפסדים שראינו.

## מה אסור לטעון
- לא "‎-6.1% היא התוצאה שלנו": השיטה עם הגבול לא הייתה חלק מההשוואה שנקבעה מראש.
- לא "חצי מעלית הוא הגבול הטוב ביותר": הוא נבחר כדי לבודד את הסיבה. על נוסעי החיפוש נוסו עוד שלושה גבולות.
- לא "‎-8% אפשרי בפועל": זו תקרה, כשסוג התנועה והעומס ידועים וקבועים.
- לא "בעומס 130% ההפרש הוא X" בלי הסתייגות: מעל 100% הוא תלוי באורך הריצה.
- השניות של הדוגמה ושל צעד ג בחלק 3 הן **תכנון ברגע הבחירה**, לא זמנים שקרו בפועל. טבלת הסבבים והגרף של צעד ג הם מחזרה אחת לכל תרחיש.
- לא "גילינו שקיבוץ קומות מגדיל קיבולת בבוקר": זה ידוע. החידוש הוא המדידה של המחיר ומתי הוא מזיק.

## נוסח למאמר

**לפרק התוצאות:**

> **Load.** We use the six demand levels of the study that introduced the simulator, 50 to 130 % of the calculated up-peak handling capacity. The value of 100 % is a reference and not a saturation point; lunch traffic, for example, can still be served at 130 %. Where the demand is higher than the cars can carry, the queue grows during the whole run, so these results hold for the measured 55 minutes only.
>
> **Why our method is faster.** Our method adds a passenger to a trip that is already planned, where DCS would start a new one. In up-peak traffic at a load of 100 %, the two methods disagreed in 39 % of the choices for lobby passengers. In these cases DCS started a new trip in 88 % and our method in 5 %. Over all three traffic patterns, our choice extended the car's route by 31 s less and picked up the new passenger 25 s sooner, at the cost of 24 s of additional delay shared by the car's other passengers. As a result, the cars had 13 to 16 % less route left when the next passenger called.
>
> **Why it loses.** Sharing a trip helps as long as the cars have free places. When every car leaves the lobby full, it only adds stops. In our largest loss (10 floors, 8 cars, 130 %), the cars left the lobby with 4.4 target floors instead of 3.6 and made 230 trips instead of 243. They carried 70 people fewer from the lobby, and at the end of the hour 69 more were waiting. The price makes this worse, because it grows with the queue: from 1.0 to 4.1 during that hour. An upper limit on the price removed the loss: above a load of 100 % the mean difference to DCS in up-peak traffic changed from +9.7 % to -1.9 %, while below it the results changed by less than one percentage point. We designed this experiment after we had seen the losses, but wrote down its expected outcome before running it on new passengers.

**לפרק הסיכום:**

> Several regularities repeated over buildings, traffic patterns and loads. A small load price almost never did harm: at 0.05 our method was faster than DCS in 359 of the 360 scenarios, and slower by 1 % in the remaining one. Up to the reference load, the wait was shorter in all 240 scenarios, while the ride was slightly longer in 232 of them. The best load price fell as the load rose. In up-peak traffic, the price of one second that it produced changed little and stayed between 0.6 and 1.4, whereas in our method it rose to 4.9. The best price depended on the traffic pattern and the load, and hardly on the building.
>
> These observations suggest three ways to improve the method. The first is an upper limit on the price; in our experiment it raised the mean gain from 5.2 to 6.1 % and reduced the largest loss from 60 to 6 %. The second is to recognise the traffic pattern and the load during operation and to adapt the price; if both were known, the gain could reach about 8 %. The third is to detect that cars leave the lobby full, and then to group passengers by target floor. We found these regularities after the comparison, so they are directions for further work and not results of it.

</div>
