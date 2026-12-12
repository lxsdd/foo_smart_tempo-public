#pragma once
#include "foobar2000/SDK/foobar2000.h"
#include <string>
#include <string_view>
#include <cstring>
#include <cstdint>

// Same admission for a real selection and the synthetic menu driver. No
// display-path fallback, playlist expansion, metadata hints or URI surgery.
namespace smart_tempo::v3 {
class NativeInput {
    HANDLE handle_ = INVALID_HANDLE_VALUE;
    BY_HANDLE_FILE_INFORMATION id_{};
    filesystem::ptr local_;
    std::wstring physical_;

    // Restrict input to an absolute drive path. Neither a device/UNC path
    // nor a named stream can be a local, whole-file selection.
    static bool local_drive(std::wstring_view path) {
        if (path.size() < 4 || path[1] != L':' || path[2] != L'\\' ||
            !((path[0] >= L'A' && path[0] <= L'Z') || (path[0] >= L'a' && path[0] <= L'z')) ||
            path.find_first_of(L":/", 2) != std::wstring_view::npos) return false;
        const wchar_t root[] = {path[0], L':', L'\\', 0};
        const auto type = ::GetDriveTypeW(root);
        return type == DRIVE_FIXED || type == DRIVE_REMOVABLE ||
            type == DRIVE_CDROM || type == DRIVE_RAMDISK;
    }

    bool same_final_path() const {
        const auto flags = FILE_NAME_NORMALIZED | VOLUME_NAME_DOS;
        const DWORD size = ::GetFinalPathNameByHandleW(handle_, nullptr, 0, flags);
        if (!size || size > 32768) return false;
        std::wstring resolved(size, L'\0');
        const DWORD n = ::GetFinalPathNameByHandleW(handle_, resolved.data(), size, flags);
        return n && n < size && ::CompareStringOrdinal(resolved.c_str(), -1,
            physical_.c_str(), -1, TRUE) == CSTR_EQUAL;
    }

    static bool identify(HANDLE file, BY_HANDLE_FILE_INFORMATION& id) {
        return file != INVALID_HANDLE_VALUE && ::GetFileType(file) == FILE_TYPE_DISK &&
            ::GetFileInformationByHandle(file, &id) &&
            !(id.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_DEVICE | FILE_ATTRIBUTE_REPARSE_POINT)) &&
            (id.nFileIndexHigh || id.nFileIndexLow);
    }

public:
    pfc::string8 canonical;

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
        // A selected SDK file URI is already openable. A global
        // canonicalization can hand it to another provider (SDK filesystem.h).
        // Admit the physical file first, as in the native qualification adapter.
        pfc::string8 native;
        if (!foobar2000_io::extract_native_path(path, native)) return "NOT_NATIVE";
        if (native.is_empty()) return "EMPTY_NATIVE";
        const pfc::stringcvt::string_wide_from_utf8 wide(native.get_ptr());
        if (!local_drive(wide.get_ptr())) return "NOT_LOCAL_DRIVE";
        physical_ = LR"(\\?\)";
        physical_ += wide.get_ptr();
        handle_ = ::CreateFileW(physical_.c_str(), GENERIC_READ, FILE_SHARE_READ,
            nullptr, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
        if (handle_ == INVALID_HANDLE_VALUE) return "NATIVE_OPEN";
        if (!identify(handle_, id_)) return "NATIVE_IDENTITY";
        if (!same_final_path()) return "FINAL_PATH";

        // Bind only the verified path, including non-ASCII names. Reject
        // a competing filesystem, a redirect or a lossy SDK round trip.
        canonical = "file://";
        canonical += native.get_ptr();
        local_ = filesystem::getLocalFS();
        const auto provider = filesystem::tryGet(canonical.get_ptr());
        if (!local_.is_valid() || !provider.is_valid() || provider.get_ptr() != local_.get_ptr())
            return "LOCAL_PROVIDER";
        if (!local_->is_our_path(canonical.get_ptr())) return "NOT_LOCAL_FS";
        if (filesystem::g_is_remote_or_unrecognized(canonical.get_ptr())) return "REMOTE_OR_UNKNOWN";
        pfc::string8 extracted;
        if (!foobar2000_io::extract_native_path(canonical.get_ptr(), extracted) ||
            std::strcmp(extracted.get_ptr(), native.get_ptr()) != 0 ||
            std::strcmp(pfc::stringcvt::string_utf8_from_wide(wide.get_ptr()).get_ptr(),
                        native.get_ptr()) != 0) return "NATIVE_ROUNDTRIP";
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
        return same_final_path() && matches(physical_.c_str());
    }

    input_decoder::ptr open_decoder(abort_callback& abort) const {
        service_ptr_t<file> file_service;
        input_decoder::ptr decoder;
        if (!local_.is_valid() || !unchanged()) return decoder;
        local_->open(file_service, canonical.get_ptr(), filesystem::open_mode_read, abort);
        const auto bytes = (static_cast<std::uint64_t>(id_.nFileSizeHigh) << 32) | id_.nFileSizeLow;
        if (!file_service.is_valid() || file_service->is_remote() ||
            file_service->get_size(abort) != bytes || file_service->get_position(abort) != 0 ||
            !unchanged()) return decoder;
        input_entry::g_open_for_decoding(decoder,file_service,canonical.get_ptr(),abort,false);
        return decoder;
    }
};
}
