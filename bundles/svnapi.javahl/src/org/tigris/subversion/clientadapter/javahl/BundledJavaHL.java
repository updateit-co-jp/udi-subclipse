/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package org.tigris.subversion.clientadapter.javahl;

import java.io.IOException;
import java.net.URISyntaxException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.Set;
import org.apache.subversion.javahl.NativeResources;
import org.apache.subversion.javahl.types.Version;
import org.eclipse.core.runtime.FileLocator;
import org.eclipse.core.runtime.Platform;
import org.osgi.framework.Bundle;
import org.tigris.subversion.clientadapter.ISVNClientWrapper;
import org.tigris.subversion.svnclientadapter.ISVNClientAdapter;
import org.tigris.subversion.svnclientadapter.javahl.JhlClientAdapter;
import org.tigris.subversion.svnclientadapter.javahl.JhlClientAdapterFactory;

/** JavaHL implementation managed by this site's Linux-specific fragment. */
public final class BundledJavaHL implements ISVNClientWrapper {
  private static final String NATIVE_ID = "jp.updateit.subclipse.javahl.linux.x86_64";
  private static final String NATIVE_PROPERTY = "subversion.native.library";
  private static final String EXPECTED = "1.15.0";
  private static String loadError;
  private static boolean checked;
  private String displayName = "JavaHL (udi-subclipse)";

  @Override
  public ISVNClientAdapter getAdapter() {
    return isAvailable() ? new JhlClientAdapter() : null;
  }

  @Override
  public String getAdapterID() {
    return JhlClientAdapterFactory.JAVAHL_CLIENT;
  }

  @Override
  public String getVersionString() {
    return isAvailable() ? EXPECTED : "Unavailable";
  }

  @Override
  public boolean isAvailable() {
    return loadError() == null;
  }

  @Override
  public void setDisplayName(String name) {
    displayName = name;
  }

  @Override
  public String getDisplayName() {
    return displayName + " " + getVersionString();
  }

  @Override
  public String getLoadErrors() {
    String error = loadError();
    return error == null ? "" : error;
  }

  private static String loadError() {
    Throwable failure = null;
    synchronized (BundledJavaHL.class) {
      if (checked) return loadError;
      try {
        load();
      } catch (IOException | URISyntaxException | RuntimeException | LinkageError e) {
        failure = e;
        loadError = "Bundled JavaHL is unavailable: " + e.getMessage()
            + "\nCheck the Linux x86_64 JavaHL feature and its native dependencies, then restart Eclipse.";
      }
      checked = true;
    }
    // An unavailable wrapper may be omitted from the UI. Report its cause once,
    // outside the initialization lock: log listeners can query adapter state too.
    if (failure != null) {
      Platform.getLog(BundledJavaHL.class).error(loadError, failure);
    }
    return loadError;
  }

  private static void load() throws IOException, URISyntaxException {
    if (!Platform.OS_LINUX.equals(Platform.getOS()) || !Platform.ARCH_X86_64.equals(Platform.getOSArch())) {
      throw new IllegalStateException("The JavaHL fragment requires Linux x86_64.");
    }
    Bundle fragment = Platform.getBundle(NATIVE_ID);
    if (fragment == null || fragment.getEntry("native/") == null) {
      throw new IllegalStateException("The Linux x86_64 JavaHL fragment is missing.");
    }
    Path dir = Path.of(FileLocator.toFileURL(fragment.getEntry("native/")).toURI()).toRealPath();
    Path jni = dir.resolve("libsvnjavahl-1.so").toRealPath();
    if (!jni.startsWith(dir)) {
      throw new IllegalStateException("The JNI file is outside its installed fragment.");
    }
    // Do not let the OS loader reuse libsvn that was already loaded by a different plug-in.
    checkNativePaths(dir, jni, false);
    synchronized (NativeResources.class) {
      String external = System.getProperty(NATIVE_PROPERTY);
      if (external != null && !jni.toString().equals(external)) {
        throw new IllegalStateException("Remove -D" + NATIVE_PROPERTY
            + " from the Eclipse launch options to use the bundled JavaHL.");
      }
      // Limit the setting to initialization and restore it even when JavaHL fails to load.
      System.setProperty(NATIVE_PROPERTY, jni.toString());
      try {
        // JavaHL retries by library name if loading the specified path fails. Load it
        // first in this bundle's class loader so a missing dependency stops here.
        System.load(jni.toString());
        checkNativePaths(dir, jni, true);
        NativeResources.loadNativeLibrary();
      } finally {
        if (external == null) {
          System.clearProperty(NATIVE_PROPERTY);
        }
      }
    }
    checkNativePaths(dir, jni, true);
    verifyVersion("JNI", NativeResources.getVersion());
    verifyVersion("libsvn", NativeResources.getRuntimeVersion());
    // The bundled adapter is created directly: its old factory's availability check
    // accepts only 1.9.x and searches the host JNI path independently of JavaHL.
    // Our probe and checks above replace that check for this managed implementation.
    ISVNClientAdapter probe = new JhlClientAdapter();
    probe.dispose();
    checkNativePaths(dir, jni, true);
  }

  private static void verifyVersion(String name, Version version) {
    if (version == null
        || !EXPECTED.equals(version.getMajor() + "." + version.getMinor() + "." + version.getPatch())) {
      throw new IllegalStateException(name + " does not match bundled JavaHL " + EXPECTED + ".");
    }
  }

  private static void checkNativePaths(Path dir, Path jni, boolean loaded) throws IOException {
    Set<Path> mapped = new HashSet<>();
    for (String line : Files.readAllLines(Path.of("/proc/self/maps"))) {
      String[] columns = line.split("\\s+", 6);
      if (columns.length < 6 || !columns[5].startsWith("/")) {
        continue;
      }
      Path path = Path.of(columns[5]);
      String name = path.getFileName().toString();
      if (name.startsWith("libsvn_") || NativeLibraryNames.isJavaHlJni(name)) {
        mapped.add(path.toRealPath());
      }
    }
    boolean jniMapped = mapped.remove(jni);
    if (mapped.stream().anyMatch(p -> !p.startsWith(dir)
        || NativeLibraryNames.isJavaHlJni(p.getFileName().toString()))) {
      throw new IllegalStateException("Another Subversion native library is already loaded.");
    }
    if (loaded && (!jniMapped
        || mapped.stream().noneMatch(p -> p.getFileName().toString().startsWith("libsvn_client-")))) {
      throw new IllegalStateException("Bundled JNI or libsvn_client was not loaded.");
    }
  }
}
