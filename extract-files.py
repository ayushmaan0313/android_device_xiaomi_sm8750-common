#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: 2024 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

from functools import partial

import extract_utils.tools
from extract_utils.fixups_blob import (
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixup_remove,
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)

namespace_imports = [
    'device/xiaomi/sm8750-common',
    'hardware/qcom-caf/wlan',
    'hardware/qcom-caf/sm8750',
    'hardware/xiaomi',
    'vendor/qcom/opensource/commonsys/display',
    'vendor/qcom/opensource/commonsys-intf/display',
    'vendor/qcom/opensource/dataservices',
]

def lib_fixup_vendor_suffix(lib: str, partition: str, *args, **kwargs):
    return f'{lib}-{partition}' if partition == 'vendor' else None

def lib_fixup_qcc_partition(lib: str, partition: str, *args, **kwargs):
    return f'{lib}_{partition}' if partition == 'system_ext' else None

lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
    (
        'libc++_shared',
        'libmialgo',
        'libaudioserviceexampleimpl',
    ): lib_fixup_remove,
    (
        'vendor.qti.qccsyshal_aidl-V1-ndk',
        'vendor.qti.qccvndhal_aidl-V1-ndk',
    ): lib_fixup_qcc_partition,
}


def lower_min_sdk_impl(max_sdk: int, ctx, file, file_path, *args, **kwargs):
    """Cap android:minSdkVersion in an APK's binary manifest.

    The OS4.0.7.0 (Android 17) Qualcomm telephony apps declare minSdkVersion 37,
    so the Android 16 package manager silently skips them at boot.
    """
    import shutil
    import struct
    import zipfile

    MIN_SDK_ATTR = 0x0101020C

    def patch_axml(data: bytes) -> bytes:
        buf = bytearray(data)
        pos = struct.unpack_from('<H', buf, 2)[0]  # skip the XML chunk header
        res_ids = []
        changed = 0
        while pos < len(buf):
            ctype, hsize, csize = struct.unpack_from('<HHI', buf, pos)
            if ctype == 0x0180:  # resource map: string index -> resource id
                res_ids = list(struct.unpack_from(f'<{(csize - hsize) // 4}I', buf, pos + hsize))
            elif ctype == 0x0102:  # start element
                ext = pos + hsize
                attr_start, attr_size, attr_count = struct.unpack_from('<HHH', buf, ext + 8)
                for i in range(attr_count):
                    a = ext + attr_start + i * attr_size
                    name = struct.unpack_from('<I', buf, a + 4)[0]
                    dtype = buf[a + 15]
                    value = struct.unpack_from('<I', buf, a + 16)[0]
                    if (name < len(res_ids) and res_ids[name] == MIN_SDK_ATTR
                            and dtype in (0x10, 0x11) and value > max_sdk):
                        struct.pack_into('<I', buf, a + 16, max_sdk)
                        changed += 1
            pos += csize
        if not changed:
            raise ValueError(f'{file_path}: no minSdkVersion above {max_sdk}')
        return bytes(buf)

    tmp = file_path + '.minsdk'
    with zipfile.ZipFile(file_path) as src, zipfile.ZipFile(tmp, 'w') as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == 'AndroidManifest.xml':
                data = patch_axml(data)
            dst.writestr(info, data, compress_type=info.compress_type)
    shutil.move(tmp, file_path)


def lower_min_sdk(fixup: blob_fixup, max_sdk: int = 36) -> blob_fixup:
    return fixup.call(partial(lower_min_sdk_impl, max_sdk), need_tmp_dir=False)


blob_fixups: blob_fixups_user_type = {
    (
        'system_ext/app/QCC/QCC.apk',
        'system_ext/app/ImsDataChannelService/ImsDataChannelService.apk',
        'system_ext/app/imssettings/imssettings.apk',
        'system_ext/app/PowerOffAlarm/PowerOffAlarm.apk',
        'system_ext/priv-app/ims/ims.apk',
        'system_ext/priv-app/qcrilmsgtunnel/qcrilmsgtunnel.apk',
        'system_ext/priv-app/QtiTelephony/QtiTelephony.apk',
        'product/app/uimgbaservice/uimgbaservice.apk',
    ): lower_min_sdk(blob_fixup()),
    'system_ext/lib64/lib-imsvt.so': blob_fixup()
        .add_needed('libdmabufheap_shim.so'),
    (
        'vendor/bin/hw/vendor.qti.media.c2@1.0-service',
        'vendor/bin/hw/vendor.qti.media.c2audio@1.0-service',
    ): blob_fixup()
        # The services allocate ComponentStore themselves with the Android 15
        # size (0x150). The class built from source is 0x160 bytes.
        .sig_replace('00 2A 80 52 ?? ?? 00 94 E1 23 00 91 F4 03 00 AA', '00 2C 80 52'),
    # AOSP does not ship Xiaomi's ODM audio module configuration. Carry its
    # four-microphone input layout into the extracted vendor configuration so
    # OZO spatial recording can open a genuine four-channel capture stream.
    'vendor/etc/audio/audio_module_config_primary.xml': blob_fixup()
        .regex_replace(
            r'(mixPort name="primary_in"[^>]*>\s*<profile[^>]*channelLayouts=")LAYOUT_MONO LAYOUT_STEREO LAYOUT_FRONT_BACK("[^>]*/>)',
            r'\1LAYOUT_MONO LAYOUT_STEREO LAYOUT_FRONT_BACK LAYOUT_2POINT0POINT2\2',
        ),
    # The framework consumes IVibrator/default. Xiaomi's stock service uses
    # the undeclared "vibratorfeature" instance even though it implements the
    # standard IVibrator interface, so align its registration with our VINTF
    # manifest while preserving the complete proprietary haptics HAL.
    'odm/bin/hw/vendor.xiaomi.hardware.vibratorfeature.service': blob_fixup()
        .binary_regex_replace(
            b'/vibratorfeature',
            b'/default\x00\x00\x00\x00\x00\x00\x00\x00',
        ),
    'odm/etc/init/vendor.xiaomi.hw.touchfeature-service.rc': blob_fixup()
        .regex_replace(
            r'(service touch-kmsg-init-sh .*\n    class main\n)',
            r'\1    user system\n'
        ),
    'vendor/etc/init/audiohalservice_qti.rc': blob_fixup()
        .regex_replace(
            r'(service set_diag_state /vendor/bin/set_diag_state\n)',
            r'\1    user system\n    group system\n'
        ),
    (
        'vendor/lib64/libwfdmmsrc_proprietary.so',
    ): blob_fixup()
        .replace_needed(
            'android.media.audio.common.types-V2-ndk.so', 
            'android.media.audio.common.types-V3-ndk.so'
        ),
     (
       'vendor/lib64/libsxrservice.so'
     ): blob_fixup()
        .replace_needed(
            'android.hardware.common-V2-ndk_platform.so',
            'android.hardware.common-V2-ndk.so'
        ),
    (
        'vendor/lib64/libqti-perfd.so',
    ): blob_fixup()
        .replace_needed('vendor.qti.hardware.display.config-V5-ndk.so', 'vendor.qti.hardware.display.config-V12-ndk.so'),
    (
        'system_ext/lib64/vendor.qti.hardware.qccsyshal@1.2-halimpl.so',
    ): blob_fixup()
        .replace_needed('libprotobuf-cpp-full-6.33.5.so', 'libprotobuf-cpp-qccx.so'),
    (
        'system_ext/lib64/libprotobuf-cpp-qccx.so',
    ): blob_fixup()
        .fix_soname()
        .add_needed('libcxx_shim.so'),
    (
        'vendor/lib64/libapengine.so',
    ): blob_fixup()
        .replace_needed('vendor.qti.hardware.display.config-V5-ndk.so', 'vendor.qti.hardware.display.config-V12-ndk.so')
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so'
        ),
     (
       'odm/bin/hw/vendor.xiaomi.hw.touchfeature-service',
       'odm/lib64/hw/displayfeature.default.so',
       'odm/lib64/libadaptivehdr.so',
       'odm/lib64/libcolortempmode.so',
       'odm/lib64/libdynamicelvss.so',
       'odm/lib64/libdither.so',
       'odm/lib64/libflatmode.so',
       'odm/lib64/libhistprocess.so',
       'odm/lib64/libmiBrightness.so',
       'odm/lib64/libmiSensorCtrl.so',
       'odm/lib64/libpaperMode.so',
       'odm/lib64/librhytheyecare.so',
       'odm/lib64/libsdr2hdr.so',
       'odm/lib64/libsre.so',
       'odm/lib64/libtruetone.so',
       'odm/lib64/libvideomode.so',
       'vendor/lib64/libgnss.so',
     ): blob_fixup()
        .replace_needed(
            'android.hardware.sensors-V2-ndk.so',
            'android.hardware.sensors-V3-ndk.so'
        ),
     (
       'odm/lib64/hw/displayfeature.default.so',
     ): blob_fixup()
        .replace_needed(
            'android.hardware.sensors-V2-ndk.so',
            'android.hardware.sensors-V3-ndk.so'
        )
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so'
        ),
    (
       'vendor/bin/hw/vendor.qti.hardware.display.composer-service',
    ): blob_fixup()
        .replace_needed(
            'vendor.qti.hardware.display.composer3-V1-ndk.so',
            'vendor.qti.hardware.display.composer3-V3-ndk.so'
        )
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so'
        ),
    (
       'vendor/lib64/libqcodec2_core.so',
    ): blob_fixup()
        .replace_needed(
            'android.hardware.graphics.common-V5-ndk.so',
            'android.hardware.graphics.common-V7-ndk.so'
        )
        .add_needed('libcodec2_shim.so'),
     (
       'odm/bin/hw/vendor.xiaomi.sensor.citsensorservice.aidl',
     ): blob_fixup()
        .replace_needed(
            'android.hardware.graphics.common-V5-ndk.so',
            'android.hardware.graphics.common-V7-ndk.so'
        )
        .replace_needed(
            'android.hardware.sensors-V2-ndk.so',
            'android.hardware.sensors-V3-ndk.so'
        )
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so'
        )
        .add_needed('libcitsensorservice_shim.so'),
     (
       'odm/lib64/libmiXmlParser.so',
       'vendor/bin/hw/audiohalservice.qti',
       'vendor/bin/poweropt-service',
       'vendor/lib64/libaodoptfeature.so',
       'vendor/lib64/libaudiocloudctrl.so',
       'vendor/lib64/libcamerapoweroptfeature.so',
       'vendor/lib64/libgamepoweroptfeature.so',
       'vendor/lib64/liblearningmodule.so',
       'vendor/lib64/liboffscreenpoweroptfeature.so',
       'vendor/lib64/libpowercallback.so',
       'vendor/lib64/libpowercore.so',
       'vendor/lib64/libpsmoptfeature.so',
       'vendor/lib64/libsdmclient.so',
       'vendor/lib64/libstandbyfeature.so',
       'vendor/lib64/libvideooptfeature.so',
     ): blob_fixup()
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so'
        ),
    (
        'vendor/lib64/libVoiceSdk.so',
        'vendor/lib64/libcapiv2uvvendor.so',
        'vendor/lib64/liblistensoundmodel2vendor.so',
    ): blob_fixup()
        .replace_needed('libtensorflowlite_c.so', 'libtensorflowlite_c_vendor.so'),
    'vendor/lib64/libtensorflowlite_c_vendor.so': blob_fixup()
        .fix_soname(),
}  # fmt: skip

module = ExtractUtilsModule(
    'sm8750-common',
    'xiaomi',
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    namespace_imports=namespace_imports,
    check_elf=True,
)

if __name__ == '__main__':
    utils = ExtractUtils.device(module)
    utils.run()
