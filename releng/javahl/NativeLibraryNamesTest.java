/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package org.tigris.subversion.clientadapter.javahl;

import java.util.List;

/** File-name checks only; never loads a library. */
public final class NativeLibraryNamesTest {
  public static void main(String[] args) {
    for (String name : List.of("libsvnjavahl-1.so", "LIBSVNJAVAHL-1.DLL",
        "svnjavahl-1.dll", "SVNJAVAHL.DLL", "liblibsvnjavahl-1.so", "liblibsvnjavahl-1.so.0",
        "liblibsvnjavahl-1.dylib", "liblibsvnjavahl-1.0.dylib", "liblibsvnjavahl-1.jnilib")) {
      if (!NativeLibraryNames.isJavaHlJni(name)) throw new AssertionError(name);
    }
    for (String name : List.of("libsvn_client-1.so.0", "libsvn_subr-1.dll",
        "liblibsvnjavahl-1.txt", "svnjavahl-notes.dll")) {
      if (NativeLibraryNames.isJavaHlJni(name)) throw new AssertionError(name);
    }
  }
}
