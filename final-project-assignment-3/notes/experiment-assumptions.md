<div dir="rtl">

# הנחות הניסוי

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
אם האלגוריתם שלנו יפסיד, תיבדק גם גרסה שבה Zoning מזהה את התנועה לפי הנוסעים האחרונים.

> Zoning is given the traffic pattern and the demand of each floor, because its paper assumes that the demand is known and does not specify a detection method in enough detail to implement. This gives Zoning more information than our method has.

### 4. ההשוואה היא בבוקר ובערב בלבד
36 תרחישים. לפי המאמר, בצהריים האזורים מתבטלים וכל מעלית משרתת את כל הבניין, אבל לא מוגדר איך נבחרת המעלית. לא ממציאים שיטה בשמו. הצהריים לא נבדקים, וזו מגבלה שתוצהר.

> We compare the methods in up-peak and down-peak traffic only. In other traffic the Zoning paper cancels the zones and does not define how a car is chosen. We did not test other traffic, which is a limitation of this study.

### 5. נוסעים שעוברים בין קומות נשארים בכל הריצות
זה קורה במציאות. בין שני אזורים שונים עוברים 3.7%–4.3% מהנוסעים בבוקר ו-7.3%–8.7% בערב, לפי הבניין (חישוב לפי האזורים של הבוקר).

> Passengers who travel between two upper floors are kept in every run.

### 6. הכלל לנוסע שעובר בין אזורים נבחר לטובת Zoning
המאמר לא מגדיר כלל. שלושה כללים (מעלית המוצא, מעלית היעד, המהירה מביניהן) נבדקים על נוסעי ניסיון, ו-Zoning מקבל את הטוב ביותר בשבילו. ההשפעה של הבחירה מדווחת.

> The paper gives no rule for a passenger who travels between two zones. We tested three rules on separate pilot streams, gave Zoning the one that suits it best, and report how much the choice matters.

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
מחכה לסבב הבא של אותה מעלית, כי רק היא משרתת את האזור שלו. המאמר לא מתייחס למצב הזה.

> With Zoning, a passenger left behind by a full car waits for the same car, because no other car serves that zone.

### 11. גבולות האזורים מחושבים במדויק
נבדקות כל החלוקות ונבחרת זו עם הציון הנמוך ביותר לפי משוואה (1). המאמר משתמש בפתרון מקורב עם עיגול. הנוסחאות עצמן לא שונו.

> We find the zone limits by checking every possible division with the paper's cost function, instead of its approximate solution with rounding.

### 12. מעלית פנויה חוזרת ללובי
זה כלל של `liftsim`, והוא חל על כל השיטות. המאמר של Zoning לא מתייחס לכך.

> Idle cars return to the lobby under every method. This is a rule of the simulator.

## תוספת לאחר סיום המאמר (סוכם)

חלק קטן על **מחיר העומס**: האלגוריתם שלנו מול `DCS`, שזהה לו בלי המחיר. מטרתו להראות מה התוספת שלנו תורמת. מתחילים בו רק אחרי שהמאמר הראשי גמור. `ETDQ` לא נכלל.

</div>
