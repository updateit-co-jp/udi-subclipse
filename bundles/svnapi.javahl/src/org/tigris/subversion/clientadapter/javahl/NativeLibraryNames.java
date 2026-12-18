/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package org.tigris.subversion.clientadapter.javahl;

import java.util.Locale;

final class NativeLibraryNames {
  private NativeLibraryNames() {}

  // NativeResources tries svnjavahl-1, libsvnjavahl-1 and svnjavahl.
  // System.mapLibraryName can add a second "lib" on Unix, or none on Windows.
  static boolean isJavaHlJni(String filename) {
    String name = filename.toLowerCase(Locale.ROOT);
    return name.startsWith("libsvnjavahl")
        || name.equals("svnjavahl-1.dll") || name.equals("svnjavahl.dll")
        || name.equals("liblibsvnjavahl-1.so") || name.startsWith("liblibsvnjavahl-1.so.")
        || (name.startsWith("liblibsvnjavahl-1.")
            && (name.endsWith(".dylib") || name.endsWith(".jnilib")));
  }
}
