#ifndef RAZRYAD_V1_H
#define RAZRYAD_V1_H
#include <stdint.h>
#include <stddef.h>
#ifdef _WIN32
#ifdef RAZRYAD_BUILD
#define RZ_API __declspec(dllexport)
#else
#define RZ_API __declspec(dllimport)
#endif
#else
#define RZ_API __attribute__((visibility("default")))
#endif
#ifdef __cplusplus
extern "C" {
#endif
typedef struct rz_int rz_int;
enum rz_status { RZ_OK=0, RZ_INVALID=1, RZ_DOMAIN=2, RZ_DIV_ZERO=3,
                 RZ_BUFFER=4, RZ_INTERNAL=5 };
enum rz_op { RZ_ADD=1, RZ_SUB, RZ_MUL, RZ_DIVREM, RZ_GCD, RZ_LCM, RZ_CMP,
             RZ_NEG, RZ_SQUARE, RZ_SQRTREM, RZ_POW, RZ_ROOTREM, RZ_AND,
             RZ_OR, RZ_XOR, RZ_NOT, RZ_SHL, RZ_SHR, RZ_FACTORIAL, RZ_FIB, RZ_BINOM };
RZ_API uint32_t razryad_v1_version(void);
/* Immutable handles. All inputs borrowed. On success release each returned
   handle once using this same provider. Output slots must be distinct and
   writable. They are unchanged on failure. Decimal bytes exclude NUL. */
RZ_API int32_t razryad_v1_parse(const char *text, size_t len, rz_int **out);
/* Since 0.3.0: 00 alone, or 01/FF followed by minimal big-endian
   magnitude. Same ownership and size-query rules as parse and format.
   Output length must not overlap the buffer. */
RZ_API int32_t razryad_v1_from_bytes(const uint8_t *data, size_t len, rz_int **out);
RZ_API int32_t razryad_v1_to_bytes(const rz_int *x, uint8_t *buf, size_t cap, size_t *len);
/* Raw unsigned or two's complement; HEX is numeric ASCII, not a byte dump.
   width=0 selects minimal output, otherwise exact bytes (HEX requires 0).
   RZ_DOMAIN: negative unsigned or width too small; never truncate.
   Same ownership, query and short-buffer rules as above. */
enum rz_encoding { RZ_UNSIGNED_BE=0, RZ_UNSIGNED_LE=1, RZ_SIGNED_BE=2,
                   RZ_SIGNED_LE=3, RZ_HEX=4 };
RZ_API int32_t razryad_v1_decode(uint32_t mode, const uint8_t *data, size_t len, rz_int **out);
RZ_API int32_t razryad_v1_encode(const rz_int *x, uint32_t mode, size_t width,
                                uint8_t *buf, size_t cap, size_t *len);
RZ_API void razryad_v1_release(rz_int *x); /* NULL allowed */
/* NULL buffer with capacity 0 queries length (OK). Short buffer: RZ_BUFFER,
   required length returned, no partial write. */
RZ_API int32_t razryad_v1_format(const rz_int *x, char *buf, size_t capacity, size_t *len);
/* b must be NULL exactly for NEG/SQUARE/SQRTREM/NOT/FACTORIAL/FIB.
   second must be non-NULL exactly for DIVREM/SQRTREM/ROOTREM.
   CMP returns -1/0/1 as an integer. Indices, shifts, degrees, exponents
   and factorial arguments limited to 0..10000; degree must be positive. */
RZ_API int32_t razryad_v1_apply(uint32_t op, const rz_int *a, const rz_int *b,
                               rz_int **out, rz_int **second);
#ifdef __cplusplus
}
#endif
#endif
