#include "razryad.h"
#include <stdio.h>
int main(void) {
    rz_int *x = NULL, *y = NULL;
    char text[64];
    size_t n = 0;
    int rc = razryad_v1_parse("100", 3, &x);
    if (!rc) rc = razryad_v1_apply(RZ_FIB, x, NULL, &y, NULL);
    if (!rc) rc = razryad_v1_format(y, text, sizeof text, &n);
    if (!rc) fwrite(text, 1, n, stdout);
    razryad_v1_release(y);
    razryad_v1_release(x);
    return rc;
}
