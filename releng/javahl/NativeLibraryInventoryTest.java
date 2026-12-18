/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package org.tigris.subversion.clientadapter.javahl;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** An inventory of empty marker files exercises the provenance logic without loading native code. */
public final class NativeLibraryInventoryTest {
  public static void main(String[] args) throws Exception {
    Path root = Path.of(args[0]).toRealPath();
    Path dir = Files.createDirectory(root.resolve("fragment"));
    Path jni = Files.createFile(dir.resolve("libsvnjavahl-1.dll")).toRealPath();
    Path client = Files.createFile(dir.resolve("libsvn_client-1.dll")).toRealPath();
    NativeLibraryInventory.verify(dir, jni, true, List.of(jni.toString(), client.toString()));
    NativeLibraryInventory.verify(dir, jni, false, List.of(root.resolve("other.dll").toString()));

    for (String name : List.of("svnjavahl-1.dll", "SVNJAVAHL.DLL",
        "liblibsvnjavahl-1.dylib", "liblibsvnjavahl-1.jnilib", "liblibsvnjavahl-1.so")) {
      Path foreign = Files.createFile(root.resolve(name));
      Path alternate = Files.createFile(dir.resolve(name));
      reject(dir, jni, true, List.of(jni.toString(), client.toString(), foreign.toString()));
      reject(dir, jni, true, List.of(jni.toString(), client.toString(), alternate.toString()));
    }
    reject(dir, jni, true, List.of(client.toString()));
    reject(dir, jni, true, List.of(jni.toString()));
    System.out.println("PASS JNI and libsvn origin inventory");
  }

  private static void reject(Path dir, Path jni, boolean loaded, List<String> paths)
      throws IOException {
    try {
      NativeLibraryInventory.verify(dir, jni, loaded, paths);
      throw new AssertionError("unexpected native inventory acceptance: " + paths);
    } catch (IllegalStateException expected) {
      // Foreign or alternate JNI and incomplete inventories must not be accepted.
    }
  }
}
