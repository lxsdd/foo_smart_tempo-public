#pragma once
#include "foobar2000/SDK/foobar2000.h"

// Same admission for a real selection and the synthetic menu driver. No
// display-path fallback, playlist expansion, metadata hints or URI surgery.
namespace smart_tempo::v3 {
class NativeInput {
    HANDLE handle_ = INVALID_HANDLE_VALUE;
    BY_HANDLE_FILE_INFORMATION id_{};

    static bool identify(HANDLE file, BY_HANDLE_FILE_INFORMATION& id) {
        return file != INVALID_HANDLE_VALUE && ::GetFileType(file) == FILE_TYPE_DISK &&
            ::GetFileInformationByHandle(file, &id) &&
            !(id.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_DEVICE)) &&
            (id.nFileIndexHigh || id.nFileIndexLow);
    }

public:
    pfc::string8 canonical;
    pfc::string8 native;
    NativeInput() = default;
    NativeInput(const NativeInput&) = delete;
    NativeInput& operator=(const NativeInput&) = delete;
    ~NativeInput() {
        if (handle_ != INVALID_HANDLE_VALUE) ::CloseHandle(handle_);
    }

    // One fixed diagnostic per failed predicate. Never return path text.
    const char* admit(const char* path, abort_callback& abort) {
        abort.check();
        if (handle_ != INVALID_HANDLE_VALUE) return "REUSED_INPUT";
        if (!path || !*path) return "MISSING_PATH";
        filesystem::g_get_canonical_path(path,canonical);
        if (canonical.is_empty()) return "EMPTY_CANONICAL";
        if (!filesystem::getLocalFS()->is_our_path(canonical.get_ptr())) return "NOT_LOCAL_FS";
        if (filesystem::g_is_remote_or_unrecognized(canonical.get_ptr())) return "REMOTE_OR_UNKNOWN";
        if (!filesystem::g_get_native_path(canonical.get_ptr(),native,abort)) return "NATIVE_RESOLUTION";
        if (native.is_empty()) return "EMPTY_NATIVE";
        const pfc::stringcvt::string_wide_from_utf8 wide(native.get_ptr());
        // Retain a read-only sharing guard through decode and EOF.
        handle_ = ::CreateFileW(wide.get_ptr(), FILE_READ_ATTRIBUTES, FILE_SHARE_READ,
            nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (handle_ == INVALID_HANDLE_VALUE) return "NATIVE_OPEN";
        if (!identify(handle_, id_)) return "NATIVE_IDENTITY";
        return nullptr;
    }

    bool matches(const wchar_t* path) const {
        if (handle_ == INVALID_HANDLE_VALUE) return false;
        const HANDLE file = ::CreateFileW(path, FILE_READ_ATTRIBUTES, FILE_SHARE_READ,
            nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (file == INVALID_HANDLE_VALUE) return false;
        BY_HANDLE_FILE_INFORMATION now{};
        const bool same = identify(file, now) &&
            now.dwVolumeSerialNumber == id_.dwVolumeSerialNumber &&
            now.nFileIndexHigh == id_.nFileIndexHigh && now.nFileIndexLow == id_.nFileIndexLow &&
            now.nFileSizeHigh == id_.nFileSizeHigh && now.nFileSizeLow == id_.nFileSizeLow;
        ::CloseHandle(file);
        return same;
    }

    bool unchanged() const {
        return matches(pfc::stringcvt::string_wide_from_utf8(native.get_ptr()).get_ptr());
    }

    input_decoder::ptr open_decoder(abort_callback& abort) const {
        service_ptr_t<file> file_service;
        input_decoder::ptr decoder;
        if (!unchanged()) return decoder;
        input_entry::g_open_for_decoding(decoder,file_service,canonical.get_ptr(),abort,false);
        return decoder;
    }
};
}
