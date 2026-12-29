<div dir="rtl">

# שתי השיטות, צעד אחר צעד

ההסבר המלא של מה שכתוב בקיצור בסעיף 2 של [הפרוטוקול](../PROTOCOL-DCS.md). הוא הבסיס לפרק "שתי השיטות" במאמר, והנוסח באנגלית נמצא בסוף. המספרים של הדוגמה: `python lessons.py report`.

## 1. מה צריך להחליט
נוסע מגיע ללובי, מקיש את קומת היעד על לוח, והמערכת אומרת לו מיד לאיזו מעלית לגשת. ההחלטה נעשית **פעם אחת לכל נוסע**, ברגע שהוא מקיש. משנים אותה רק אם המעלית התמלאה והוא לא הצליח להיכנס.

כשמחליטים, יודעים רק על האנשים שכבר הקישו. לא יודעים מי יגיע בעוד דקה.

## 2. מה שתי השיטות עושות באותו אופן
בכל פעם שנוסע חדש מקיש, עושים לכל מעלית:

1. **מתכננים את המסלול שלה בלי הנוסע:** באילו קומות היא תעצור ומתי.
2. **מתכננים אותו שוב, עם הנוסע:** מוסיפים את האיסוף שלו ואת הירידה שלו.
3. **נותנים למעלית ציון** לפי ההבדל בין שני המסלולים.

הנוסע מקבל את המעלית עם **הציון הנמוך ביותר**. ההבדל בין השיטות הוא רק בציון.

## 3. הדוגמה: מה קורה, שלב אחר שלב
זה מקרה אמיתי מהריצות: בניין של 10 קומות, צהריים, עומס 50%. קודם רואים מה קורה, ובחלקים 4 עד 6 מוסבר למה כל שיטה בחרה כך.

![הסיפור: הקריאה, הבחירה של DCS והבחירה שלנו](../charts/dcs-example.png)

### המצב ברגע הקריאה (הציור השמאלי)
- **נוסע 1** עומד בקומה 4, רוצה לרדת ללובי, ומקיש.
- **מעלית A** בקומה 9, עם אדם אחד שיורד **בקומה 4**. כלומר היא תעצור ליד נוסע 1 בכל מקרה, ואחרי זה אין לה מה לעשות.
- **מעלית B** בלובי. האדם האחרון יוצא ממנה, והיא ריקה.

השאלה: איזו מעלית תיקח את נוסע 1?

### מה קורה עם DCS (הציור האמצעי)
| שנייה | מה קורה |
|---|---|
| 0 | נוסע 1 מקיש. DCS נותנת לו את **B**. |
| 4 | B עוזבת את הלובי **ריקה** ועולה לקומה 4. |
| 8 | **נוסע 2** מגיע ללובי, בדרך לקומה 8. B יצאה לפני 4 שניות, והוא מחכה. |
| 15 | **A ו-B נפתחות שתיהן בקומה 4, כמעט באותו רגע.** מ-A יוצא אדם, ול-B נכנס נוסע 1. |
| 21 | שתיהן יוצאות מקומה 4. **A ריקה.** |
| 33 | B חוזרת ללובי. נוסע 1 יוצא, ונוסע 2 נכנס אחרי 25 שניות של המתנה. |
| 64 | נוסע 2 מגיע לקומה 8. |

**הבזבוז:** שתי מעליות הגיעו לאותה קומה באותו זמן, כשאחת הספיקה. בינתיים הלובי נשאר בלי מעלית.

### מה קורה אצלנו (הציור הימני)
| שנייה | מה קורה |
|---|---|
| 0 | נוסע 1 מקיש. אנחנו נותנים לו את **A**, שבדרך אליו ממילא. B נשארת בלובי. |
| 8 | **נוסע 2** מגיע ללובי. B עומדת שם, והוא **נכנס מיד**. |
| 15 | A נפתחת בקומה 4. האדם שלה יוצא, ונוסע 1 נכנס. |
| 22 | הדלתות של A נפתחות שוב, כי עוד אדם הגיע לקומה 4 ורוצה ללובי. |
| 37 | נוסע 2 מגיע לקומה 8. |
| 43 | נוסע 1 מגיע ללובי. |

### מה יצא מזה
| מהקריאה עד היעד | DCS | שלנו |
|---|---|---|
| נוסע 1 | 36 שניות | 43 שניות |
| **נוסע 2** | **57 שניות** | **29 שניות** |

נוסע 1 הפסיד 7 שניות, רובן בגלל האדם שהצטרף בשנייה 22. נוסע 2 הגיע כמעט בחצי מהזמן.

(בבניין יש מעלית שלישית, שאינה בציור. ברגע הקריאה היא בדיוק בקומה 4, אבל היא עולה לקומה 8, ולכן הייתה מביאה את נוסע 1 ללובי מאוחר יותר.)

## 4. הציון של DCS
DCS מחברת שני דברים:

1. **הזמן של הנוסע החדש**, מעכשיו עד קומת היעד.
2. **העיכוב לאנשים שכבר שייכים למעלית**, כולם יחד. למשל, עצירה נוספת שמעכבת שני אנשים ב-9 שניות כל אחד עולה 18.

| מתוכנן, בשניות | מעלית A | מעלית B |
|---|---|---|
| הזמן של נוסע 1 עד הלובי | 33.2 | 32.5 |
| העיכוב לאחרים | 0 | 0 |
| **הציון של DCS** | 33.2 | **32.5** |

**DCS שולחת את B, כדי לחסוך 0.7 שנייה.**

אם המעלית תהיה מלאה, נוספות לציון 600 שניות. לכן בוחרים מעלית מלאה רק כשאין ברירה.

## 5. מה DCS לא רואה
מעלית B הייתה פנויה. עכשיו היא תעלה לקומה 4 ותחזור, ותהיה **תפוסה 39 שניות** בשביל אדם אחד. DCS לא סופרת את זה, כי זה לא מפריע לאף אחד שכבר הקיש.

זה מפריע לנוסע **הבא**, שעוד לא הקיש.

## 6. מה אנחנו מוסיפים
אנחנו מוסיפים לציון **מחיר על כל שנייה שבה המסלול של המעלית מתארך**:

> הציון שלנו = הציון של DCS + `mu` × הארכת המסלול

`mu` הוא המחיר של שנייה אחת:

> `mu` = מחיר העומס × מספר האנשים במערכת / מספר המעליות

- **האנשים במערכת** הם כל מי שמחכה או נוסע עכשיו. כשיש הרבה אנשים, כנראה יגיעו עוד, ולכן מעלית פנויה שווה יותר. בבניין ריק המחיר קרוב ל-0.
- **מחיר העומס** הוא ה"משקל" של השיטה: מספר קבוע שאנחנו בוחרים. בהשוואה הוא 0.15 **בכל התרחישים**. מה שמשתנה במהלך הריצה הוא מספר האנשים, ולכן גם `mu`.

בדוגמה יש 3 אנשים ו-3 מעליות, ולכן `mu` = 0.15 × 3 / 3 = 0.15.

| מתוכנן, בשניות | מעלית A | מעלית B |
|---|---|---|
| הציון של DCS | 33.2 | 32.5 |
| הארכת המסלול | 18.5 | 38.7 |
| המחיר שלנו (× 0.15) | 2.8 | 5.8 |
| **הציון שלנו** | **36.0** | 38.3 |

**אנחנו בוחרים ב-A**, ומעלית B נשארת בלובי.

## 7. האם זה באמת השתלם?
הרצנו את אותה ריצה פעמיים, ושינינו **רק את הבחירה הזאת**. היא שינתה את הזמן של 8 אנשים בסך הכול: נוסע 1 הגיע מאוחר יותר, כל שבעת האחרים הגיעו מוקדם יותר, וביחד נחסכו 34 שניות. אחר כך שתי הריצות זהות.

לא כל בחירה נגמרת כל כך טוב, ובחרנו את הדוגמה כי קל לעקוב אחריה. מה שקובע הוא הממוצע על כל התרחישים ([התוצאות](dcs-results.md)).

## 8. מה חשוב לזכור
- **מחיר עומס 0 הוא בדיוק DCS.** לכן כל הבדל בתוצאות בא מהמחיר.
- **המחיר גדל עם מספר האנשים.** זה מה שעוזר בעומס רגיל, וזה גם מה שמזיק בבוקר עמוס ([ההסבר](dcs-patterns.md)).
- **המעליות נוסעות אותו דבר בשתי השיטות.** רק בחירת המעלית שונה.
- **DCS-P0**, השיטה השנייה באותו מאמר, מיועדת לאנשים עם מוגבלויות והיא מחוץ לתחום שלנו. היא מתעלמת מהעיכוב שנוסע כזה גורם לאחרים, ויכולה להעביר נוסע אחר למעלית אחרת כדי לפנות לו מקום. בלי נוסעים כאלה היא זהה ל-DCS.

## נוסח למאמר (טיוטה)

> **Common part.** A passenger registers the target floor at the landing and is told at once which car to take. For each car *c*, the controller plans the route twice: without the new passenger, and with the pickup and the drop-off of this passenger added. Both methods give each car a cost and choose the car with the lowest one. They differ only in the cost.
>
> **DCS.** The cost is the passenger's own time to destination, plus the delay to the passengers who already belong to the car:
>
> `J_DCS(c) = (T_c − t) + Σ_k w_k · max(0, τ'_k − τ_k) + 600 · [car c would be too full]`
>
> Here *t* is the present time and *T_c* the planned arrival at the target floor. *τ_k* and *τ'_k* are the planned times of stop *k* without and with the new passenger, and *w_k* is the number of passengers who board or alight there. The second method of the same study, DCS-P0, is meant for passengers with access requirements: it ignores the delay that they cause to others, and it can move other passengers to another car to make room. Without such passengers the two are identical, so we compare our method with DCS.
>
> **Our method.** DCS counts only passengers who have already called. A choice that delays none of them can still keep a car busy for a long time, and the next passenger pays for it. We therefore add a price for each second by which the car's route becomes longer:
>
> `J_ours(c) = J_DCS(c) + μ · (E'_c − E_c)`, with `μ = p · N / C`
>
> *E_c* and *E'_c* are the times at which the car finishes its route without and with the new passenger, *N* is the number of people who wait or ride, *C* is the number of cars, and *p* is the load price, a constant (0.15 in our comparison). With *p* = 0 the method is DCS.
>
> **Example.** Figure X shows one choice from the simulation (10 floors, three cars, lunch traffic at 50 % load). Passenger 1 on floor 4 wants to go down to the lobby. Car A is on its way down and stops on floor 4 anyway. Car B is empty in the lobby. DCS sends car B, because the passenger then arrives 0.7 s sooner (32.5 against 33.2 s). However, this keeps car B busy for 38.7 s, while the route of car A becomes only 18.5 s longer. With three people in the system, one second of route costs 0.15, and our method chooses car A (36.0 against 38.3). Eight seconds later passenger 2 calls in the lobby. With the choice of DCS, car B left the lobby empty four seconds before. Both cars then open on floor 4 at almost the same time, car A continues empty, and passenger 2 waits 25 s for car B and needs 57 s to the target floor. With our choice, car B is still in the lobby, and passenger 2 needs 29 s. Passenger 1 needs 43 s instead of 36 s. We repeated the run with only this choice changed: it affected eight passengers and saved 34 s in total.

> **Caption:** One choice in which the methods differ, and what follows from it. The times are measured in two runs that differ only in this choice. The example was chosen because it is easy to follow; the comparison itself uses the mean of all scenarios. The third car of the building is not shown.

</div>
