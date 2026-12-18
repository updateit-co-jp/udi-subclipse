/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * This program is made available under the terms of the Eclipse Public License v1.0.
 * SPDX-License-Identifier: EPL-1.0
 */

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** Exercises reporting and path checks only. Never loads a native candidate. */
public final class JavaHLSmokeTest {
  private static final String HEADER = "Dynamic libraries:\n";

  public static void main(String[] args) throws Exception {
    JavaHLSmoke.checkTarget("win32-x86_64", "Windows 11", "amd64");
    JavaHLSmoke.checkTarget("macosx-x86_64", "Mac OS X", "x86_64");
    JavaHLSmoke.checkTarget("macosx-aarch64", "Mac OS X", "aarch64");
    expectFailure(() -> JavaHLSmoke.checkTarget("win32-x86_64", "Windows 11", "aarch64"));
    expectFailure(() -> JavaHLSmoke.checkTarget("macosx-aarch64", "Mac OS X", "x86_64"));

    String dll = "C:\\Program Files\\JNI\\libsvnjavahl-1.dll";
    String line = "0x1000 - 0x2000 \t" + dll + "\r\n";
    String so = "/Library/Java HL/libsvn_client-1.0.dylib";
    if (!JavaHLSmoke.parseDynamicLibraries(HEADER + line, true).equals(List.of(dll))
        || !JavaHLSmoke.parseDynamicLibraries(HEADER + "0x1000 \t" + so, false).equals(List.of(so))) {
      throw new AssertionError("Module path was altered");
    }
    for (String report : List.of(HEADER, "unknown\n" + line, HEADER + "0x1000 bad",
        HEADER + line.repeat(128), HEADER + "0x1 \t" + "a".repeat(259),
        HEADER + line.replace("JNI", "J?I"))) {
      expectFailure(() -> JavaHLSmoke.parseDynamicLibraries(report, true));
    }

    // The caller supplies a disposable, empty directory.
    Path folder = Path.of(args[0]).toRealPath();
    Path libs = Files.createDirectory(folder.resolve("native files"));
    Path jni = Files.createFile(libs.resolve("libsvnjavahl-1.dll"));
    Path client = Files.createFile(libs.resolve("LIBSVN_CLIENT-1.DLL"));
    Path extra = Files.createFile(libs.resolve("LIBSVNJAVAHL-2.dll"));
    Path external = Files.createFile(folder.resolve(client.getFileName()));
    JavaHLSmoke.verifyLoaded(jni, libs, List.of(jni.toString(), client.toString()));
    expectFailure(() -> JavaHLSmoke.verifyLoaded(jni, libs, List.of(client.toString())));
    expectFailure(() -> JavaHLSmoke.verifyLoaded(jni, libs, List.of(jni.toString())));
    expectFailure(() -> JavaHLSmoke.verifyLoaded(jni, libs,
        List.of(jni.toString(), client.toString(), extra.toString())));
    expectFailure(() -> JavaHLSmoke.verifyLoaded(jni, libs,
        List.of(jni.toString(), client.toString(), external.toString())));
    // These names are also candidates in Apache JavaHL NativeResources.loadNativeLibrary.
    for (String alias : List.of("SVNJavaHL-1.DLL", "svnjavahl.dll",
                                "liblibsvnjavahl-1.so", "liblibsvnjavahl-1.dylib")) {
      for (Path dir : List.of(folder, libs)) {
        Path otherJni = Files.createFile(dir.resolve(alias));
        expectFailure(() -> JavaHLSmoke.verifyLoaded(jni, libs,
            List.of(jni.toString(), client.toString(), otherJni.toString())));
      }
    }
    System.out.println("PASS: synthetic JVM target and library origin checks");
  }

  private static void expectFailure(Check check) throws Exception {
    try {
      check.run();
    } catch (IllegalStateException expected) {
      return;
    }
    throw new AssertionError("Unexpected success");
  }

  @FunctionalInterface
  private interface Check {
    void run() throws Exception;
  }
}
