/*
 * Copyright (c) 2026 udi-subclipse contributors.
 * This program is made available under the terms of the Eclipse Public License v1.0.
 * SPDX-License-Identifier: EPL-1.0
 */

import java.io.ByteArrayOutputStream;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.jar.JarFile;

import javax.management.ObjectName;

import org.apache.subversion.javahl.SVNClient;
import org.apache.subversion.javahl.SVNRepos;
import org.apache.subversion.javahl.types.Depth;
import org.apache.subversion.javahl.types.Revision;
import org.apache.subversion.javahl.types.Status;
import org.apache.subversion.javahl.types.Version;

public final class JavaHLSmoke {
  public static void main(String[] args) throws Exception {
    require(Runtime.version().feature() >= 21, "JDK 21 or later is required");
    checkTarget(args.length == 6 ? args[5] : "linux-x86_64",
        System.getProperty("os.name"), System.getProperty("os.arch"));
    String expected = args[0];
    Path api = Path.of(args[1]);
    Path jni = Path.of(args[2]);
    Path libs = Path.of(args[3]);
    Path sandbox = Path.of(args[4]);
    try (JarFile jar = new JarFile(api.toFile())) {
      require(jar.getManifest() != null, "JavaHL API jar has no manifest");
      String version = jar.getManifest().getMainAttributes().getValue("Bundle-Version");
      require(expected.equals(version), "API jar version: expected " + expected + ", got " + version);
    }
    Path loadedApi = Path.of(SVNClient.class.getProtectionDomain().getCodeSource().getLocation().toURI());
    require(Files.isSameFile(api, loadedApi), "Unexpected JavaHL API jar: " + loadedApi);
    SVNClient client = new SVNClient();
    try {
      verifyVersion("JNI", expected, client.getVersion());
      verifyVersion("libsvn", expected, client.getRuntimeVersion());
      verifyNativePaths(jni, libs);
      testRepository(client, sandbox);
      verifyNativePaths(jni, libs);
    } finally {
      client.dispose();
    }
    System.out.println("PASS: local FSFS import, checkout, status, diff, commit and update");
  }

  private static void testRepository(SVNClient client, Path sandbox) throws Exception {
    Path repoPath = sandbox.resolve("local-repository");
    SVNRepos repos = new SVNRepos();
    try {
      repos.create(repoPath.toFile(), false, false, null, SVNRepos.FSFS);
    } finally {
      repos.dispose();
    }
    String url = repoPath.toFile().toURI().toASCIIString().replaceFirst("^file:/", "file:///");
    client.setConfigDirectory(sandbox.resolve("svn-config").toString());
    String httpsPort = System.getProperty("subclipse.smoke.httpsPort");
    if (httpsPort != null) {
      int port = Integer.parseInt(httpsPort);
      require(port > 1023 && port <= 65535, "Invalid loopback test port");
      url = "https://localhost:" + port + "/svn";
      client.username("fixture");
      client.password(Files.readString(sandbox.resolve("test-password")).strip());
    }

    Path seed = Files.createDirectory(sandbox.resolve("seed"));
    String path = "test file.txt";
    String before = "before\n";
    String after = "after\n";
    Files.writeString(seed.resolve(path), before);
    AtomicLong imported = new AtomicLong(-1);
    client.doImport(seed.toString(), url, Depth.infinity, false, false, false, null,
        null, items -> "seed", info -> imported.set(info.getRevision()));
    require(imported.get() == 1, "Expected import as r1");

    Path first = sandbox.resolve("first");
    Path second = sandbox.resolve("second");
    for (Path wc : new Path[] {first, second}) {
      long revision = client.checkout(url, wc.toString(), Revision.HEAD, Revision.HEAD,
          Depth.infinity, false, false);
      require(revision == 1 && Files.readString(wc.resolve(path)).equals(before),
          "Checkout did not produce expected r1 content");
    }

    Path edited = first.resolve(path);
    Files.writeString(edited, after);
    AtomicBoolean modified = new AtomicBoolean();
    client.status(edited.toString(), Depth.empty, false, true, false, false, false, false,
        null, (name, status) -> modified.set(status.getTextStatus() == Status.Kind.modified));
    require(modified.get(), "Status failed to report edited file");

    ByteArrayOutputStream diff = new ByteArrayOutputStream();
    // The native diff checks relativeToDir in Subversion's canonical dirent format.
    client.diff(svnDirent(edited), Revision.UNSPECIFIED, Revision.BASE, Revision.WORKING,
        svnDirent(first), diff, Depth.empty, null, false, false, false, false, false, false);
    String patch = diff.toString(StandardCharsets.UTF_8).replace("\r\n", "\n");
    require(patch.contains("-before\n") && patch.contains("+after\n"), "Unexpected diff");

    AtomicLong committed = new AtomicLong(-1);
    client.commit(Set.of(edited.toString()), Depth.empty, false, false, null, null,
        items -> "edit", info -> committed.set(info.getRevision()));
    require(committed.get() == 2, "Commit did not create r2");

    long[] revisions = client.update(Set.of(second.toString()), Revision.HEAD, Depth.infinity,
        false, false, false, false);
    require(revisions.length == 1 && revisions[0] == 2
        && Files.readString(second.resolve(path)).equals(after), "Update did not retrieve r2");
    for (Path wc : new Path[] {first, second}) {
      // 1.15 can write WC format 32; the default must remain readable by 1.14.
      verifyWorkingCopyFormat(wc);
    }
    System.out.println("Working-copy format: 31 (both working copies)");
  }

  private static void verifyWorkingCopyFormat(Path wc) throws Exception {
    // SQLite header: user_version is the big-endian 32-bit field at offset 60.
    try (var db = new java.io.DataInputStream(Files.newInputStream(wc.resolve(".svn/wc.db")))) {
      db.skipNBytes(60);
      int format = db.readInt();
      require(format == 31, "Expected working-copy format 31, got " + format);
    }
  }

  private static String svnDirent(Path path) {
    return path.toAbsolutePath().normalize().toString().replace(java.io.File.separatorChar, '/');
  }

  private static void verifyVersion(String component, String expected, Version actual) {
    require(actual != null, "No version returned for " + component);
    String numeric = actual.getMajor() + "." + actual.getMinor() + "." + actual.getPatch();
    require(expected.equals(numeric), component + " version: expected " + expected + ", got " + numeric);
    System.out.println(component + " " + numeric);
  }

  static void checkTarget(String target, String os, String arch) {
    boolean x64 = "x86_64".equals(arch) || "amd64".equals(arch);
    boolean match = switch (target) {
      case "win32-x86_64" -> os.startsWith("Windows") && x64;
      case "macosx-x86_64" -> "Mac OS X".equals(os) && x64;
      case "macosx-aarch64" -> "Mac OS X".equals(os) && "aarch64".equals(arch);
      case "linux-x86_64" -> "Linux".equals(os) && x64;
      default -> false;
    };
    require(match, "Wrong JVM for " + target + ": " + os + " " + arch);
  }

  // HotSpot VM.dynlibs reports a tab before the file name on Windows and
  // macOS. Reject unknown formats or ambiguous data rather than treating a
  // partial inventory as proof that no other Subversion library was loaded.
  static List<String> parseDynamicLibraries(String report, boolean windows) {
    var lines = report.lines().toList();
    require(!lines.isEmpty() && "Dynamic libraries:".equals(lines.get(0)),
        "Unexpected VM.dynlibs header");
    List<String> paths = new ArrayList<>();
    for (String line : lines.subList(1, lines.size())) {
      if (line.isBlank()) {
        continue;
      }
      int separator = line.indexOf('\t');
      require(separator > 0, "Unsupported VM.dynlibs entry");
      String path = line.substring(separator + 1);
      require(!path.isBlank() && path.indexOf('\t') < 0, "Ambiguous VM.dynlibs entry");
      if (windows) {
        // OpenJDK 21 uses GetModuleFileNameExA, MAX_PATH and a 128-module buffer.
        require(path.length() < 259 && path.indexOf('?') < 0 && path.indexOf('\uFFFD') < 0,
            "VM.dynlibs reported a possibly truncated or lossy Windows path");
      }
      paths.add(path);
    }
    require(!paths.isEmpty() && (!windows || paths.size() < 128),
        "VM.dynlibs inventory is empty or possibly truncated");
    return paths;
  }

  private static List<String> nativePaths() throws Exception {
    if ("Linux".equals(System.getProperty("os.name"))) {
      List<String> paths = new ArrayList<>();
      for (String line : Files.readAllLines(Path.of("/proc/self/maps"))) {
        String[] fields = line.split("\\s+", 6);
        if (fields.length == 6 && fields[5].startsWith("/")) {
          paths.add(fields[5]);
        }
      }
      return paths;
    }
    var server = ManagementFactory.getPlatformMBeanServer();
    var command = new ObjectName("com.sun.management:type=DiagnosticCommand");
    String report = (String) server.invoke(command, "vmDynlibs", null, null);
    return parseDynamicLibraries(report, System.getProperty("os.name").startsWith("Windows"));
  }

  private static void verifyNativePaths(Path jni, Path libs) throws Exception {
    verifyLoaded(jni.toRealPath(), libs.toRealPath(), nativePaths());
  }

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

  static void verifyLoaded(Path jni, Path libs, List<String> paths) throws Exception {
    Set<Path> loaded = new HashSet<>();
    for (String entry : paths) {
      Path path = Path.of(entry);
      String name = path.getFileName().toString().toLowerCase(Locale.ROOT);
      if (name.startsWith("libsvn_") || isJavaHlJni(name)) {
        require(path.isAbsolute(), "Not an absolute Subversion library path: " + path);
        loaded.add(path.toRealPath());
      }
    }
    require(loaded.remove(jni), "The selected JNI file is not loaded: " + jni);
    require(loaded.stream().noneMatch(p ->
        isJavaHlJni(p.getFileName().toString())),
        "Unexpected additional JNI library: " + loaded);
    require(loaded.stream().allMatch(p -> p.startsWith(libs)),
        "Unexpected libsvn origin (expected all under " + libs + "): " + loaded);
    require(loaded.stream().anyMatch(p ->
        p.getFileName().toString().toLowerCase(Locale.ROOT).startsWith("libsvn_client-")),
        "No shared libsvn_client loaded");
  }

  private static void require(boolean condition, String message) {
    if (!condition) {
      throw new IllegalStateException(message);
    }
  }
}
