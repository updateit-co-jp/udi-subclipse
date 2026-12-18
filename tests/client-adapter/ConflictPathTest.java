/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package org.tigris.subversion.subclipse.ui.conflicts;

import org.eclipse.core.runtime.IPath;
import org.eclipse.core.runtime.Path;

public final class ConflictPathTest {
  public static void main(String[] args) {
    IPath root = new Path("/workspace");
    check(root, "/workspace/project/message.日本語.tmp", "project/message.日本語.tmp");
    check(root, "/workspace/project/.hidden.tmp", "project/.hidden.tmp");
    check(root, "/workspace/project/a.txt", "project/a.txt");
    check(root, "/workspace-old/p/a.txt", "/workspace-old/p/a.txt");
    check(root, "/workspace", "/workspace");
    check(root, "/other/1.2.tmp", "/other/1.2.tmp");
    check(new Path("/"), "/file.tmp", "file.tmp");
    check(null, "/other/file", "/other/file");
    System.out.println("PASS: JavaHL conflict paths");
  }

  private static void check(IPath workspace, String source, String expected) {
    String actual = ConflictPath.forDisplay(workspace, new Path(source));
    if (!actual.equals(new Path(expected).toOSString())) throw new AssertionError(actual);
  }
}
