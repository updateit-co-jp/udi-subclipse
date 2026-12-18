package org.tigris.subversion.subclipse.ui.history;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.eclipse.core.runtime.NullProgressMonitor;
import org.eclipse.jface.viewers.StructuredSelection;
import org.tigris.subversion.subclipse.core.ISVNRemoteResource;
import org.tigris.subversion.subclipse.core.history.ILogEntry;
import org.tigris.subversion.subclipse.core.history.LogEntryChangePath;
import org.tigris.subversion.svnclientadapter.ISVNLogMessageChangePath;
import org.tigris.subversion.svnclientadapter.SVNRevision;
import org.tigris.subversion.svnclientadapter.SVNRevisionRange;
import org.tigris.subversion.svnclientadapter.SVNUrl;

/** Exercises the production history preflight with isolated, counted SVN lookups. */
public class HistoryRevertPathsTest {
  private static final String PATH = "/trunk";

  public static void main(String[] args) throws Exception {
    SVNUrl url = new SVNUrl("file:///test-repository/trunk");
    ISVNRemoteResource source =
        proxy(
            ISVNRemoteResource.class,
            (object, method, values) ->
                switch (method.getName()) {
                  case "getUrl" -> url;
                  case "getRepositoryRelativePath" -> PATH;
                  default -> throw new AssertionError(method);
                });

    Row cached = new Row(7);
    Row equalRevision = new Row(7);
    Row other = new Row(4);
    LogEntryChangePath[] available = paths(cached.entry, 'M');
    check(ranges(source, available, cached).length == 1 && cached.lookups.get() == 0, "cache hit");
    check(
        ranges(source, available, equalRevision).length == 1 && equalRevision.lookups.get() == 1,
        "the same revision in a different row is not a cache hit");
    check(
        ranges(source, available, cached, other).length == 2
            && cached.lookups.get() == 0
            && other.lookups.get() == 1,
        "mixed rows only look up cache misses");
    check(
        ranges(source, paths(cached.entry, 'A'), other, cached).length == 0
            && cached.lookups.get() == 0
            && other.lookups.get() == 2,
        "cached original add still blocks the whole selection");
    check(
        ranges(source, new LogEntryChangePath[0], cached).length == 1
            && cached.lookups.get() == 1,
        "empty cache is not reused");
    other.action = 'A';
    check(
        ranges(source, available, cached, other).length == 0 && other.lookups.get() == 3,
        "newly fetched original add also blocks the whole selection");
    NullProgressMonitor canceled = new NullProgressMonitor();
    canceled.setCanceled(true);
    try {
      SVNHistoryPage.getRevisionRanges(
          new StructuredSelection(other.entry), source, available, canceled);
      throw new AssertionError("did not stop on cancellation");
    } catch (InterruptedException expected) {
      check(other.lookups.get() == 3, "no lookups on cancellation");
    }

    System.out.println("PASS: 7 cases for cached history paths and reverse-merge preflight");
  }

  private static SVNRevisionRange[] ranges(
      ISVNRemoteResource source, LogEntryChangePath[] cached, Row... rows)
      throws InterruptedException {
    List<ILogEntry> entries = java.util.Arrays.stream(rows).map(row -> row.entry).toList();
    return SVNHistoryPage.getRevisionRanges(
        new StructuredSelection(entries), source, cached, new NullProgressMonitor());
  }

  private static LogEntryChangePath[] paths(ILogEntry entry, char action) {
    ISVNLogMessageChangePath path =
        proxy(
            ISVNLogMessageChangePath.class,
            (object, method, values) ->
                switch (method.getName()) {
                  case "getPath" -> PATH;
                  case "getAction" -> action;
                  default -> throw new AssertionError(method);
                });
    return new LogEntryChangePath[] {new LogEntryChangePath(entry, path)};
  }

  private static final class Row {
    final ILogEntry entry;
    final AtomicInteger lookups = new AtomicInteger();
    char action = 'M';

    Row(long revision) {
      entry =
          proxy(
              ILogEntry.class,
              (object, method, values) ->
                  switch (method.getName()) {
                    case "getRevision" -> new SVNRevision.Number(revision);
                    case "getLogEntryChangePaths" -> {
                      lookups.incrementAndGet();
                      yield paths((ILogEntry) object, action);
                    }
                    default -> throw new AssertionError(method);
                  });
    }
  }

  private static <T> T proxy(Class<T> type, InvocationHandler handler) {
    return type.cast(
        Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[] {type}, handler));
  }

  private static void check(boolean condition, String description) {
    if (!condition) throw new AssertionError(description);
  }
}
