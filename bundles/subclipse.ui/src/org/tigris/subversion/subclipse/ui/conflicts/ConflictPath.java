/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package org.tigris.subversion.subclipse.ui.conflicts;

import org.eclipse.core.runtime.IPath;

/** Display a JavaHL conflict that cannot be mapped to an Eclipse resource. */
public final class ConflictPath {
  private ConflictPath() {}

  public static String forDisplay(IPath workspace, IPath path) {
    // The location is the actual target, even when its name ends in ".tmp".
    if (workspace != null && workspace.isPrefixOf(path)
        && workspace.segmentCount() < path.segmentCount()) {
      return path.makeRelativeTo(workspace).toOSString();
    }
    return path.toOSString();
  }
}
