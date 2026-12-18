/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package org.tigris.subversion.clientadapter.javahl;

import java.io.IOException;
import java.util.List;

/** Portable parser checks only. These are not macOS runtime tests. */
public final class MacLibraryPathsTest {
  private static final String HEADER = "Dynamic libraries:\n";

  public static void main(String[] args) throws Exception {
    String first = "/Applications/Eclipse IDE/plugin/native/libsvnjavahl-1.dylib";
    String second = "/System/Library/dyld";
    var paths = MacLibraryPaths.parse(HEADER + "0x1010 \t" + first + "\n0x2010 \t" + second + "\n");
    if (!paths.equals(List.of(first, second))) throw new AssertionError("paths changed");
    for (String invalid : List.of("", HEADER, "Libraries:\n0x1010 \t" + first, HEADER + "0x1",
        HEADER + "0x1010 \t", HEADER + "0x1010 \t\t" + first,
        HEADER + "0x1010 \t/part\uFFFDial", HEADER + "0x1010 \t" + first + "\nmalformed")) {
      try {
        MacLibraryPaths.parse(invalid);
        throw new AssertionError("invalid native library inventory accepted");
      } catch (IOException expected) {
        // Unknown inventory formats must not be treated as an empty set of unrelated modules.
      }
    }
    System.out.println("PASS macOS VM.dynlibs parser");
  }
}
