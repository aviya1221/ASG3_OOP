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

## 3. הדוגמה
זו בחירה אמיתית מהריצות: בניין של 10 קומות עם 3 מעליות, בוקר, עומס 100%. נוסע בלובי רוצה להגיע ל**קומה 3**.

- **מעלית A** נמצאת ליד קומה 8 ויורדת ללובי, לאסוף שני אנשים שכבר מחכים שם. אחד נוסע לקומה 4 והשני לקומה 5.
- **מעלית B** נמצאת בקומה 8 ועומדת לעלות, עם נוסע אחד לקומה 9. אחרי זה היא **פנויה**.

(המעלית השלישית יקרה יותר בשתי השיטות, ולכן היא לא מופיעה כאן.)

![הבחירה: המסלול של כל מעלית והציון שלה](../charts/dcs-example.png)

## 4. הציון של DCS
DCS מחברת שני דברים:

1. **הזמן של הנוסע החדש**, מעכשיו עד קומת היעד.
2. **העיכוב לאנשים שכבר שייכים למעלית**, כולם יחד.

| | מעלית A | מעלית B |
|---|---|---|
| הזמן של הנוסע עד קומה 3 | 37.5 | 50.1 |
| העיכוב לאחרים | שני אנשים × 9.5 = 19.0 | 0 |
| **הציון של DCS** | 56.5 | **50.1** |

**DCS בוחרת ב-B**, כי שם הוא לא מפריע לאף אחד.

אם המעלית תהיה מלאה, נוספות לציון 600 שניות. לכן בוחרים מעלית מלאה רק כשאין ברירה.

## 5. מה DCS לא רואה
מעלית B הייתה מתפנה בעוד 13 שניות. עכשיו היא תרד במיוחד ללובי, תיסע לקומה 3 ותתפנה רק בעוד 56 שניות. **היא תפוסה 44 שניות יותר, בשביל אדם אחד.** במעלית A אותו נוסע מאריך את המסלול ב-9.5 שניות בלבד.

מי ישלם על זה? הנוסע **הבא**, שיצטרך מעלית פנויה. DCS לא סופרת אותו, כי הוא עוד לא הקיש.

## 6. מה אנחנו מוסיפים
אנחנו מוסיפים לציון **מחיר על כל שנייה שבה המסלול מתארך**:

> הציון שלנו = הציון של DCS + `mu` × הארכת המסלול

`mu` הוא המחיר של שנייה אחת:

> `mu` = מחיר העומס × מספר האנשים במערכת / מספר המעליות

- **האנשים במערכת** הם כל מי שמחכה או נוסע עכשיו. כשיש הרבה אנשים, כנראה יגיעו עוד, ולכן מעלית פנויה שווה יותר. בבניין ריק המחיר קרוב ל-0.
- **מחיר העומס** הוא מספר קבוע שאנחנו בוחרים. בהשוואה הוא 0.15. הוא ה"משקל" של השיטה.

בדוגמה יש 7 אנשים ו-3 מעליות, ולכן `mu` = 0.15 × 7 / 3 = 0.35. כלומר כל שנייה של מסלול עולה כמו 0.35 שניות של נוסע.

| | מעלית A | מעלית B |
|---|---|---|
| הציון של DCS | 56.5 | 50.1 |
| הארכת המסלול | 9.5 | 43.6 |
| המחיר שלנו (× 0.35) | 3.3 | 15.3 |
| **הציון שלנו** | **59.8** | 65.4 |

**אנחנו בוחרים ב-A.** הנוסע שלנו גם מגיע מוקדם יותר (37.5 במקום 50.1), ושני האנשים האחרים מתעכבים 9.5 שניות כל אחד. מעלית B נשארת פנויה לנוסע הבא.

## 7. מה חשוב לזכור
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
> **Example.** Figure X shows one choice from the simulation (10 floors, 3 cars, morning traffic at the reference load). A passenger in the lobby wants to go to floor 3. Car A is on its way down to the lobby to pick up two passengers for floors 4 and 5. Car B carries one passenger to floor 9 and is free afterwards. DCS chooses car B (50.1 against 56.5), because nobody else is delayed. However, car B is then busy for 43.6 s longer, and car A for only 9.5 s. With seven people in the system, one second of route costs 0.35, and our method chooses car A (59.8 against 65.4). Car B remains free for the next passenger.

> **Caption:** One choice in which the methods differ. Left: planned route of each car; blue is the time added by the new passenger, who travels from the lobby to floor 3. Right: the cost of each car. DCS adds the two grey parts, our method also the blue part. The lower cost of each method is bold. The third car costs more in both methods and is not shown.

</div>
