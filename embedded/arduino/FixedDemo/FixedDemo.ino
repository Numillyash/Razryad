#include <RazryadFixed.h>

using Integer = razryad::Fixed<8>;
static Integer a, b, q, r, work[3];

void setup() {
  Serial.begin(9600);
  const uint16_t x[] = {7}, y[] = {3};
  bool ok = a.load(x, 1, true) && b.load(y, 1, false)
         && a.divrem(b, q, r) && q.negative() && q.limb(0) == 3 && r.limb(0) == 2
         && b.pow(4, q, work) && q.limb(0) == 81
         && q.rootrem(3, a, r, work) && a.limb(0) == 4 && r.limb(0) == 17;
  Serial.println(ok ? F("Razryad OK") : F("Razryad FAIL"));
}

void loop() {}
