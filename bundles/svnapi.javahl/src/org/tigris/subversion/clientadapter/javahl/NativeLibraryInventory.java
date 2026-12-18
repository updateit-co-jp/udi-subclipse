/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package org.tigris.subversion.clientadapter.javahl;

import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;

/** Verify already-loaded library paths without loading or selecting other native libraries. */
final class NativeLibraryInventory {
  private NativeLibraryInventory() {}

  static void verify(Path dir, Path jni, boolean loaded, List<String> paths) throws IOException {
    boolean jniMapped = false;
    boolean clientMapped = false;
    for (String entry : paths) {
      Path path = Path.of(entry);
      if (path.getFileName() == null) continue;
      String name = path.getFileName().toString().toLowerCase(Locale.ROOT);
      boolean jniName = NativeLibraryNames.isJavaHlJni(name);
      if (!jniName && !name.startsWith("libsvn_")) continue;
      if (!path.isAbsolute()) throw new IOException("Relative Subversion native library path.");
      Path real = path.toRealPath();
      String realName = real.getFileName().toString().toLowerCase(Locale.ROOT);
      if (!real.startsWith(dir)
          || ((jniName || NativeLibraryNames.isJavaHlJni(realName)) && !real.equals(jni))) {
        throw new IllegalStateException("Another Subversion native library is already loaded.");
      }
      jniMapped |= real.equals(jni);
      clientMapped |= realName.startsWith("libsvn_client-");
    }
    if (loaded && (!jniMapped || !clientMapped)) {
      throw new IllegalStateException("Bundled JNI or libsvn_client was not loaded.");
    }
  }
}
