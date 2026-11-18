# SPDX-License-Identifier: Apache-2.0
# Installs the OS4.0.7.0 extphonelib.jar in place of the source-built one, which lacks
# com.qti.extphone.Nr5gNtnMode used by the OS4 QtiTelephony (com.qti.phone).
LOCAL_PATH := $(call my-dir)
include $(CLEAR_VARS)
LOCAL_MODULE := extphonelib_os4
LOCAL_MODULE_CLASS := ETC
LOCAL_MODULE_STEM := extphonelib.jar
LOCAL_SRC_FILES := extphonelib.jar
LOCAL_MODULE_PATH := $(TARGET_OUT_SYSTEM_EXT)/framework
LOCAL_OVERRIDES_MODULES := extphonelib
include $(BUILD_PREBUILT)
