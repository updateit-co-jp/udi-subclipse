/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package org.tigris.subversion.subclipse.ui.authentication;

import java.util.Arrays;

/** JavaHL must not pass a legacy Windows certificate-store alias as an SSL/SSH filename. */
public class KeyFileHistoryTest {
  public static void main(String[] args) {
    KeyFilesManager manager = new KeyFilesManager();
    String[] saved = KeyFilesManager.previousKeyFiles;
    try {
      check(manager, new String[0]);
      check(manager, new String[] {"MSCAPI", "MSCAPI;", "MSCAPI;old;name"});
      String certificate = "C:/証明書/my key.p12";
      String key = "MSCAPI-device.key";
      check(manager, new String[] {certificate, key}, certificate, key);
      check(manager, new String[] {"MSCAPI;old", certificate, "MSCAPI", key, "/a/MSCAPI;file"},
          certificate, key, "/a/MSCAPI;file");
      check(manager, new String[] {null, "", key, "MSCAPI;name"}, key);
    } finally {
      KeyFilesManager.previousKeyFiles = saved;
    }
    System.out.println("PASS: file candidates and unmodified legacy key history");
  }

  private static void check(KeyFilesManager manager, String[] history, String... expected) {
    KeyFilesManager.previousKeyFiles = history.clone();
    String[] actual = manager.getPreviousKeyFilePaths();
    if (!Arrays.equals(expected, actual)) throw new AssertionError("Incorrect file candidates");
    if (actual.length != 0) actual[0] = "changed";
    if (!Arrays.equals(history, manager.getPreviousKeyFiles())) {
      throw new AssertionError("Changed persisted history while reading file candidates");
    }
  }
}
