<div dir="rtl">

# הנחות הניסוי

> **עדכון, 28.12.2026:** הקובץ הזה שייך להשוואה הקודמת, מול Dynamic Zoning. ההנחות של ההשוואה מול DCS נמצאות ב-[PROTOCOL-DCS.md](../PROTOCOL-DCS.md), סעיף 8.

ההנחות שעליהן מבוססת ההשוואה. **כולן יוצהרו במאמר.** לכל הנחה יש נוסח באנגלית, בסיס לפרק השיטה. שינוי בהנחה מתועד כאן לפני ההרצה הרשמית.

## שני המאמרים והתפקיד של כל אחד

| מאמר | מה לוקחים ממנו |
|---|---|
| Chan, So & Lam, *Dynamic Zoning in Elevator Traffic Control* | את האלגוריתם היריב: Zoning |
| Vallavaraj (2026), `liftsim` | את הסימולטור, הבניינים והנוסעים. בתוספת שבסוף: גם את התוצאות שפורסמו ל-`DCS` |

אין קשר בין המאמרים, ו-Zoning לא נבדק במקור ב-`liftsim`.

## הנחות שסוכמו

### 1. כל השיטות רצות באותו סימולטור
אותם בניינים, מעליות, חוקי תנועה ונוסעים. רק בחירת המעלית שונה.

> All methods run in the same simulator, on the same buildings and passenger streams. Only the rule that chooses the car differs.

### 2. האלגוריתם שלנו לא מקבל מידע מראש
הוא מכיר רק את מי שכבר הזמין ואת מצב המעליות. הוא לא יודע מה סוג התנועה, ולא מי יזמין בהמשך.

> Our method knows only the calls made so far and the state of the cars. It is not told the traffic pattern or any future call.

### 3. Zoning כן מקבל את סוג התנועה ואת הביקוש בכל קומה
המאמר מניח שהביקוש ידוע (סעיף 3), ומזכיר דרכים לזהות את סוג התנועה בלי פירוט שמספיק למימוש (סעיף 2). זה יתרון ליריב. לא נבדקת היכולת שלו לזהות את התנועה.
תוכננה גם גרסה שבה Zoning מזהה את התנועה לפי הנוסעים האחרונים, למקרה שהאלגוריתם שלנו יפסיד. אחרי הפיילוט הוחלט לא לבדוק אותה, והיתרון של Zoning מוצהר.

> Zoning is given the traffic pattern and the demand of each floor, because its paper assumes that the demand is known and does not specify a detection method in enough detail to implement. This gives Zoning more information than our method has.

### 4. ההשוואה היא בבוקר ובערב בלבד
36 תרחישים. לפי המאמר, בצהריים האזורים מתבטלים וכל מעלית משרתת את כל הבניין, אבל לא מוגדר איך נבחרת המעלית. לא ממציאים שיטה בשמו. הצהריים לא נבדקים, וזו מגבלה שתוצהר.

> We compare the methods in up-peak and down-peak traffic only. In other traffic the Zoning paper cancels the zones and does not define how a car is chosen. We did not test other traffic, which is a limitation of this study.

### 5. נוסעים שעוברים בין קומות נשארים בכל הריצות
זה קורה במציאות. בין שני אזורים שונים עוברים 3.7%–4.3% מהנוסעים בבוקר ו-7.3%–8.7% בערב, לפי הבניין (חישוב לפי האזורים של הבוקר).

> Passengers who travel between two upper floors are kept in every run.

### 6. הכלל לנוסע שעובר בין אזורים נבחר לטובת Zoning
המאמר לא מגדיר כלל, ורק מניח שתנועה בין קומות היא מינימלית (עמ' 133). שלושה כללים נבדקו על נוסעי ניסיון: 36 תרחישים, 20 חזרות בכל אחד. נבחר **"המהירה מביניהן"**: מבין מעלית המוצא ומעלית היעד, זו שצפויה להביא את הנוסע ליעד מוקדם יותר. מעלית שצפויה להיות מלאה מקבלת קנס של 600 שניות, כמו בשיטה שלנו.

בכמה אחוזים ה-RT900 של כל כלל גבוה מזה של הכלל הטוב ביותר באותו תרחיש, בממוצע:

| | מעלית המוצא | מעלית היעד | המהירה מביניהן |
|---|---|---|---|
| בוקר | 1.76% | 5.83% | 0.07% |
| ערב | 9.43% | 4.40% | 0.00% |
| הכול | 5.59% | 5.11% | 0.04% |

המקור: `pilot.py` ו-`results/pilot-rules.csv`.

> The paper gives no rule for a passenger who travels between two zones; it assumes that such traffic is minimal. We tested three rules on separate pilot streams and gave Zoning the best one: of the two cars that serve the passenger's floors, the one expected to reach the target floor first, with a 600 s penalty for a car expected to be full. With either of the other two rules, the mean time to destination was on average 5 to 6 % above the best rule.

### 7. בלי עיקופים
המעליות ב-`liftsim` לא מרחיקות נוסע מהיעד שלו. לכן נבדקת גרסת Classic שלנו עם מחיר העומס, ולא Balanced הרשמית.

> The simulator's cars never carry a rider away from the target floor, so we test our method without detours, not the full system of our project.

### 8. לא משחזרים את התוצאות של מאמר ה-Zoning
הוא מפרסם רק אחוזי שיפור מול מערכת שלא מתוארת. אנחנו מממשים את השיטה ובודקים אותה בתנאים אחרים.

> We implemented Zoning from its paper. We do not claim to reproduce its published results, because its baseline is not described.

### 9. החלק הדינמי נבדק רק חלקית
בכל תרחיש סוג התנועה קבוע והביקוש אחיד בין הקומות, ולכן האזורים לא משתנים במהלך ריצה.

> Demand is constant and uniform over the floors in each scenario, so the zones do not change during a run.

### 10. מי שנשאר בחוץ כי המעלית מלאה (Zoning)
המאמר לא מתייחס למצב הזה. נוסע שרק מעלית אחת משרתת אותו (מהלובי, אל הלובי או בתוך אזור אחד) מחכה לסבב הבא של אותה מעלית. נוסע שעובר בין שני אזורים מקבל את המעלית השנייה שמותרת לו.

> The paper does not say what happens to a passenger left behind by a full car. In our implementation the passenger waits for the same car, because no other car serves that zone. A passenger who travels between two zones is given the other of the two permitted cars.

### 11. גבולות האזורים מחושבים במדויק
נבדקות כל החלוקות ונבחרת זו עם הציון הנמוך ביותר לפי משוואה (1). המאמר משתמש בפתרון מקורב עם עיגול. הנוסחאות עצמן לא שונו.

> We find the zone limits by checking every possible division with the paper's cost function, instead of its approximate solution with rounding.

### 12. מעלית פנויה חוזרת ללובי
זה כלל של `liftsim`, והוא חל על כל השיטות. המאמר של Zoning לא מתייחס לכך.

> Idle cars return to the lobby under every method. This is a rule of the simulator.

### 13. מחיר העומס של השיטה שלנו נבחר בפיילוט
בפרויקט המחיר הוא 0.25. איתו, בהשוואה ראשונה על נוסעי ניסיון, ההפרש הממוצע מול Zoning היה ‎+0.1%, עם הפסדים בבוקר עמוס. אחרי ההשוואה הזאת נבדקו גם 0.1, 0.5 ו-1, ונבחר **0.1**, שבו ההפרש היה הנמוך ביותר (‎-5.2%). כלל הבחירה נכתב לפני הבדיקה. המחיר זהה בכל התרחישים, כי השיטה לא יודעת את סוג התנועה. 0.1 הוא הערך הנמוך ביותר שנבדק. סדר הניסויים המלא: [pilot-log.md](pilot-log.md).

> The load price of our method was chosen on separate pilot streams. With 0.25, the value used in our project, the pilot showed no mean advantage over Zoning and clear losses in heavy up-peak traffic. We then tested 0.1, 0.5 and 1, and kept 0.1, which had the lowest mean RT900 relative to Zoning. The same price is used in every scenario. It is the lowest value that we tested, so a lower one might do better.

### 14. המדד הוא הזמן מההזמנה ועד ההגעה ליעד (RT900)
זהו מדד של `liftsim`. מי שעברו לו יותר מ-900 שניות, או שלא הגיע עד סוף הריצה, נספר כ-900. כך נוסעים תקועים לא נעלמים מהממוצע. נמדדים הנוסעים שהזמינו בין שנייה 300 ל-3600, והריצה נמשכת עד 4500, ולכן אחרי כל אחד עוקבים לפחות 900 שניות. המדד לא מבדיל בין 1,000 ל-3,000 שניות, ולכן מדווח גם אחוז הנוסעים שעברו 900.

> The main measure is RT900, the mean time from the call to the arrival at the target floor, where a passenger who needs more than 900 s counts as 900 s. Passengers who never arrive are therefore included. We measure passengers who call between 300 s and 3600 s; each run lasts 4500 s, so every one of them is followed for at least 900 s. Because the limit hides how long the longest trips are, we also report the share of passengers above 900 s.

## תוספת לאחר סיום המאמר (סוכם)

חלק קטן על **מחיר העומס**: האלגוריתם שלנו מול `DCS`, שזהה לו בלי המחיר. מטרתו להראות מה התוספת שלנו תורמת. מתחילים בו רק אחרי שהמאמר הראשי גמור. `ETDQ` לא נכלל.

</div>
