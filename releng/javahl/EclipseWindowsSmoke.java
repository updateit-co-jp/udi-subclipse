/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * SPDX-License-Identifier: EPL-1.0
 */
package jp.updateit.subclipse.p2smoke;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import org.eclipse.core.runtime.Platform;
import org.eclipse.core.runtime.preferences.InstanceScope;
import org.eclipse.equinox.app.IApplication;
import org.eclipse.equinox.app.IApplicationContext;
import org.osgi.framework.Bundle;
import org.tigris.subversion.clientadapter.Activator;
import org.tigris.subversion.subclipse.core.SVNException;
import org.tigris.subversion.subclipse.core.SVNProviderPlugin;
import org.tigris.subversion.svnclientadapter.ISVNClientAdapter;
import org.tigris.subversion.svnclientadapter.SVNRevision;
import org.tigris.subversion.svnclientadapter.SVNUrl;

/** Test-only Equinox application. Only manipulates repositories under the supplied fixture root. */
public final class EclipseWindowsSmoke implements IApplication {
  private static final String LEGACY = "org.tigris.subversion.clientadapter.svnkit";
  private static final String SAMPLE = "file with space.txt";
  private static final String ORIGINAL = "repository original\n";
  private static final String CHANGED = "this text came from the existing working copy\n";
  private static final String NATIVE = "jp.updateit.subclipse.javahl";

  @Override
  public Object start(IApplicationContext context) throws Exception {
    String[] args = (String[]) context.getArguments().get(IApplicationContext.APPLICATION_ARGS);
    require(args.length == 5, "Expected mode, fixture, native version, core bundle version, legacy adapter flag");
    String mode = args[0];
    Path root = Path.of(args[1]).toRealPath();
    String version = args[2];
    require(
        Platform.getBundle(SVNProviderPlugin.ID).getVersion().toString().equals(args[3]),
        "unexpected Subclipse core version");
    if (mode.equals("broken")) {
      testMissingLibrary();
    } else {
      require(mode.equals("fresh") || mode.equals("legacy") || mode.equals("upgrade"), "mode");
      testLocalRepository(mode, root, version, Boolean.parseBoolean(args[4]));
    }
    // The runner records actual modules while this exact JVM is still alive.
    if (!mode.equals("legacy")) {
      Path ready = root.resolve(mode + ".ready");
      Path checked = root.resolve(mode + ".checked");
      Files.createFile(ready);
      long until = System.nanoTime() + java.util.concurrent.TimeUnit.SECONDS.toNanos(30);
      while (!Files.exists(checked) && System.nanoTime() < until) Thread.sleep(50);
      require(Files.exists(checked), "runner did not verify JVM native-module origins");
    }
    System.out.println("PASS SUBCLIPSE_ECLIPSE " + mode);
    return EXIT_OK;
  }

  @Override
  public void stop() {}

  private static void testMissingLibrary() throws Exception {
    require(Platform.getBundle(NATIVE) != null, "JavaHL host omitted from missing DLL test");
    var manager = SVNProviderPlugin.getPlugin().getSVNClientManager();
    try {
      ISVNClientAdapter selected = manager.getSVNClient();
      manager.returnSVNClient(selected);
      throw new AssertionError("Missing bundled native dependency returned a client");
    } catch (SVNException expected) {
      String message = expected.getMessage();
      require(
          message != null && message.contains("JavaHL"),
          "expected JavaHL diagnostic, got: " + message);
      System.out.println("Unavailable as expected: " + message);
    }
    require(Activator.getDefault().getClientAdapter("svnkit") == null, "SVNKit fallback");
    require(Activator.getDefault().getClientAdapter("commandline") == null, "command-line fallback");
    require(Activator.getDefault().getClientAdapter("javahl") == null, "JavaHL fallback");
  }

  private static void testLocalRepository(String mode, Path root, String version, boolean migrateSvnKit) throws Exception {
    var preferences = InstanceScope.INSTANCE.getNode("org.tigris.subversion.subclipse.ui");
    Bundle legacy = Platform.getBundle(LEGACY);
    var core = SVNProviderPlugin.getPlugin();
    boolean old = mode.equals("legacy");
    if (old) {
      // Seed the state of a dev1 workspace whose user selected the legacy adapter.
      require((legacy != null) == migrateSvnKit && Platform.getBundle(NATIVE) == null,
          "dev1 feature selection");
      preferences.put("pref_svninterface", "svnkit");
      preferences.put("udi.p2smoke.marker", "keep-through-upgrade");
      preferences.flush();
      var repositories = core.getRepositories();
      SVNUrl repo = url(root.resolve("migration repo"));
      var location = repositories.getRepository(repo.toString(), false);
      location.setLabel("retained Windows fixture");
      repositories.addOrUpdateRepository(location);
      if (!migrateSvnKit) {
        require(
            Files.readString(root.resolve("existing WC").resolve(SAMPLE)).equals(CHANGED),
            "dev1 workspace fixture with an existing uncommitted edit");
        return;
      }
    }
    // dev1 without an optional adapter opens a modal warning if it initializes its client
    // manager. That case only sets up old workspace state; do not invoke the adapter at all.
    var manager = core.getSVNClientManager();
    if (old) {
      manager.setSvnClientInterface("svnkit");
    } else {
      require(
          manager.getSvnClientInterface().equals("javahl"), "JavaHL not selected by Subclipse");
      if (mode.equals("upgrade")) {
        require("svnkit".equals(preferences.get("pref_svninterface", "")), "legacy preference");
        require(
            "keep-through-upgrade".equals(preferences.get("udi.p2smoke.marker", "")),
            "workspace preference did not survive");
        require((legacy != null) == migrateSvnKit, "legacy feature setting not preserved");
        require(legacy == null || legacy.getState() != Bundle.ACTIVE, "legacy adapter must stay inactive");
      } else {
        require(legacy == null, "SVNKit adapter in fresh Windows installation");
      }
      require(Activator.getDefault().getClientAdapter("svnkit") == null, "legacy adapter available");
      require(Activator.getDefault().getClientAdapter("commandline") == null, "CLI available");
    }
    ISVNClientAdapter client = core.getSVNClient();
    try {
      client.setConfigDirectory(root.resolve("svn-config").toFile());
      String impl = client.getClass().getName();
      if (old) {
        require(impl.contains(".svnkit.") && legacy.getState() == Bundle.ACTIVE, impl);
        // A local FSFS commit author is not a credential; setting it avoids an IDE prompt.
        client.setUsername("fixture");
      } else {
        require(impl.endsWith(".JhlClientAdapter"), impl);
        inspectVersions(version);
      }
      System.out.println("Actual Subclipse client: " + impl);
      if (mode.equals("fresh")) {
        seed(client, root, "fresh repo");
        if (!migrateSvnKit) {
          seed(client, root, "migration repo");
          Path existing = root.resolve("existing WC");
          client.checkout(url(root.resolve("migration repo")), existing.toFile(), SVNRevision.HEAD, true);
          Files.writeString(existing.resolve(SAMPLE), CHANGED);
        }
        exercise(client, url(root.resolve("fresh repo")),
            root.resolve("fresh wc"), root.resolve("fresh observer"), ORIGINAL);
      } else {
        SVNUrl repo = url(root.resolve("migration repo"));
        Path existing = root.resolve("existing WC");
        var repositories = core.getRepositories();
        if (old) {
          // SVNKit 1.8 cannot open an FSFS repository created in the current native format.
          seed(client, root, "migration repo");
          client.checkout(repo, existing.toFile(), SVNRevision.HEAD, true);
          require(Files.readString(existing.resolve(SAMPLE)).equals(ORIGINAL), "legacy checkout");
          Files.writeString(existing.resolve(SAMPLE), CHANGED);
        } else {
          require(
              Arrays.stream(repositories.getKnownRepositories(null)).anyMatch(
                  site -> repo.equals(site.getUrl())
                      && "retained Windows fixture".equals(site.getLabel())),
              "registered legacy repository missing");
          exercise(client, repo, existing, root.resolve("migration observer"), CHANGED);
          require(legacy == null || legacy.getState() != Bundle.ACTIVE, "SVNKit activated after upgrade");
        }
      }
    } finally {
      manager.returnSVNClient(client);
    }
  }

  private static void seed(ISVNClientAdapter client, Path root, String name) throws Exception {
    Path repo = root.resolve(name);
    Path files = Files.createDirectory(root.resolve(name + " seed"));
    Files.writeString(files.resolve(SAMPLE), ORIGINAL);
    client.createRepository(repo.toFile(), ISVNClientAdapter.REPOSITORY_FSTYPE_FSFS);
    client.doImport(files.toFile(), url(repo), "seed r1", true);
  }

  private static SVNUrl url(Path repo) throws Exception {
    return new SVNUrl(repo.toUri().toASCIIString().replaceFirst("/$", ""));
  }

  private static void exercise(
      ISVNClientAdapter client, SVNUrl repo, Path first, Path second, String before) throws Exception {
    if (!Files.exists(first)) client.checkout(repo, first.toFile(), SVNRevision.HEAD, true);
    Path changed = first.resolve(SAMPLE);
    Path observed = second.resolve(SAMPLE);
    require(Files.readString(changed).equals(before), "first working-copy content");
    client.checkout(repo, second.toFile(), SVNRevision.HEAD, true);
    require(Files.readString(observed).equals(ORIGINAL), "observer's r1 content");
    if (before.equals(ORIGINAL)) Files.writeString(changed, CHANGED);
    require(client.commit(new java.io.File[] {changed.toFile()}, "test r2", false) == 2, "commit r2");
    require(client.update(second.toFile(), SVNRevision.HEAD, true) == 2, "update to r2");
    require(Files.readString(observed).equals(CHANGED), "observer recovered the committed content");
  }

  private static void inspectVersions(String expected) throws Exception {
    Bundle host = Platform.getBundle(NATIVE);
    require(host != null, "no p2 JavaHL host");
    // JavaHL is deliberately private to the host's OSGi classloader.
    var natives = host.loadClass("org.apache.subversion.javahl.NativeResources");
    for (String method : new String[] {"getVersion", "getRuntimeVersion"}) {
      Object version = natives.getMethod(method).invoke(null);
      require(version != null, "null native version for " + method);
      Class<?> type = version.getClass();
      String numeric =
          type.getMethod("getMajor").invoke(version) + "."
              + type.getMethod("getMinor").invoke(version) + "."
              + type.getMethod("getPatch").invoke(version);
      require(expected.equals(numeric), method + ": " + numeric);
      System.out.println(method + ": " + numeric);
    }
  }

  private static void require(boolean ok, String message) {
    if (!ok) throw new AssertionError(message);
  }
}
