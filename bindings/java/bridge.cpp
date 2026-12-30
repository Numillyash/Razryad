#include <jni.h>
#include "../../abi/razryad.h"
#include <memory>
#include <string>
#include <stdexcept>

namespace {
using Handle = std::unique_ptr<rz_int, decltype(&razryad_v1_release)>;
void check(int status) {
    if (status) throw std::runtime_error("Razryad status " + std::to_string(status));
}
Handle parse(JNIEnv* env, jstring s) {
    rz_int* value = nullptr;
    if (s) {
        const char* text = env->GetStringUTFChars(s, nullptr);
        if (!text) throw std::bad_alloc();
        int rc = razryad_v1_parse(text, env->GetStringUTFLength(s), &value);
        env->ReleaseStringUTFChars(s, text);
        check(rc);
    }
    return Handle(value, razryad_v1_release);
}
std::string decimal(const rz_int* x) {
    size_t n;
    check(razryad_v1_format(x, nullptr, 0, &n));
    std::string s(n, ' ');
    check(razryad_v1_format(x, s.data(), n, &n));
    return s;
}
}

extern "C" JNIEXPORT jstring JNICALL Java_org_razryad_Razryad_compute(
        JNIEnv* env, jclass, jint op, jstring a, jstring b) {
    try {
        if (razryad_v1_version() != 1) throw std::runtime_error("ABI mismatch");
        auto x = parse(env, a), y = parse(env, b);
        rz_int *p = nullptr, *q = nullptr;
        bool pair = op == RZ_DIVREM || op == RZ_SQRTREM || op == RZ_ROOTREM;
        check(razryad_v1_apply(op, x.get(), y.get(), &p, pair ? &q : nullptr));
        Handle first(p, razryad_v1_release), second(q, razryad_v1_release);
        auto result = decimal(p);
        if (q) result += " " + decimal(q);
        return env->NewStringUTF(result.c_str());
    } catch (const std::exception& e) {
        if (!env->ExceptionCheck()) {
            auto type = env->FindClass("java/lang/ArithmeticException");
            if (type) env->ThrowNew(type, e.what());
        }
        return nullptr;
    }
}
