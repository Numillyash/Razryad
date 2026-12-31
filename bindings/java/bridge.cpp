#include <jni.h>
#include <vector>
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

namespace {
void fail(JNIEnv* env, const char* message, const char* type = "java/lang/ArithmeticException") {
    if (!env->ExceptionCheck()) {
        auto cls = env->FindClass(type);
        if (cls) env->ThrowNew(cls, message);
    }
}
}

extern "C" JNIEXPORT jlong JNICALL Java_org_razryad_BigInt_parseNative(
        JNIEnv* env, jclass, jstring input) {
    try {
        if (razryad_v1_version() != 1) throw std::runtime_error("ABI mismatch");
        auto x = parse(env, input);
        return reinterpret_cast<jlong>(x.release());
    } catch (const std::exception& e) {
        fail(env, e.what(), "java/lang/NumberFormatException");
        return 0;
    }
}

extern "C" JNIEXPORT void JNICALL Java_org_razryad_BigInt_releaseNative(
        JNIEnv*, jclass, jlong ptr) {
    razryad_v1_release(reinterpret_cast<rz_int*>(ptr));
}

extern "C" JNIEXPORT jstring JNICALL Java_org_razryad_BigInt_formatNative(
        JNIEnv* env, jclass, jlong ptr) {
    try {
        return env->NewStringUTF(decimal(reinterpret_cast<rz_int*>(ptr)).c_str());
    } catch (const std::exception& e) {
        fail(env, e.what());
        return nullptr;
    }
}

extern "C" JNIEXPORT void JNICALL Java_org_razryad_BigInt_applyNative(
        JNIEnv* env, jclass, jint op, jlong a, jlong b, jlongArray slots) {
    try {
        rz_int *p = nullptr, *q = nullptr;
        const jsize count = env->GetArrayLength(slots);
        check(razryad_v1_apply(op, reinterpret_cast<rz_int*>(a), reinterpret_cast<rz_int*>(b),
                               &p, count == 2 ? &q : nullptr));
        Handle first(p, razryad_v1_release), second(q, razryad_v1_release);
        jlong values[] = {reinterpret_cast<jlong>(p), reinterpret_cast<jlong>(q)};
        env->SetLongArrayRegion(slots, 0, q ? 2 : 1, values);
        if (!env->ExceptionCheck()) {
            first.release();
            second.release();
        }
    } catch (const std::exception& e) {
        fail(env, e.what());
    }
}

extern "C" JNIEXPORT jlong JNICALL Java_org_razryad_BigInt_decodeNative(
        JNIEnv* env, jclass, jbyteArray data, jint mode) {
    if (razryad_v1_version() != 1) {
        fail(env, "ABI mismatch");
        return 0;
    }
    const jsize n = env->GetArrayLength(data);
    if (!n) {
        fail(env, "Empty binary integer", "java/lang/NumberFormatException");
        return 0;
    }
    auto bytes = env->GetByteArrayElements(data, nullptr);
    if (!bytes) return 0;
    rz_int* value = nullptr;
    auto src = reinterpret_cast<const uint8_t*>(bytes);
    const auto rc = mode == -1 ? razryad_v1_from_bytes(src, n, &value)
                               : razryad_v1_decode(mode, src, n, &value);
    env->ReleaseByteArrayElements(data, bytes, JNI_ABORT);
    if (rc == RZ_INVALID) fail(env, "Invalid Razryad binary integer", "java/lang/NumberFormatException");
    else if (rc != RZ_OK) fail(env, "Binary import failed");
    return reinterpret_cast<jlong>(value);
}

extern "C" JNIEXPORT jbyteArray JNICALL Java_org_razryad_BigInt_encodeNative(
        JNIEnv* env, jclass, jlong address, jint mode, jint width) {
    try {
        auto x = reinterpret_cast<const rz_int*>(address);
        size_t n;
        auto encode = [&](uint8_t* dst, size_t cap) {
            check(mode == -1 ? razryad_v1_to_bytes(x, dst, cap, &n)
                             : razryad_v1_encode(x, mode, width, dst, cap, &n));
        };
        encode(nullptr, 0);
        if (n > INT32_MAX) throw std::length_error("Integer too large for Java array");
        std::vector<uint8_t> bytes(n);
        encode(bytes.data(), bytes.size());
        auto result = env->NewByteArray(static_cast<jsize>(n));
        if (result) env->SetByteArrayRegion(result, 0, static_cast<jsize>(n),
                                             reinterpret_cast<const jbyte*>(bytes.data()));
        return result;
    } catch (const std::exception& e) {
        fail(env, e.what());
        return nullptr;
    }
}
