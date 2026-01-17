
// Simple AI screening: age 22–35 and GPA >= 2.7
function simpleAI(age, gpa){
  const okAge = age >= 22 && age <= 35;
  const okGPA = gpa >= 2.7;
  return (okAge && okGPA) ? 'مستوفي الشروط ✅' : 'غير مستوفي الشروط ❌';
}
