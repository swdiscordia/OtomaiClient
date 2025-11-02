using System;
using System.Collections.Generic;
using System.Linq;

namespace DofusHeadlessClient.Game
{
    /// <summary>
    /// Manages character movement and pathfinding.
    /// </summary>
    public class MovementManager
    {
        private readonly WorldManager _worldManager;

        public MovementManager(WorldManager worldManager)
        {
            _worldManager = worldManager;
        }

        /// <summary>
        /// Calculate path from source to destination cell.
        /// Uses A* pathfinding algorithm.
        /// </summary>
        public List<int>? CalculatePath(int fromCellId, int toCellId, MapData map)
        {
            if (fromCellId == toCellId)
            {
                return new List<int> { fromCellId };
            }

            if (!IsCellWalkable(fromCellId, map) || !IsCellWalkable(toCellId, map))
            {
                return null;
            }

            var openSet = new List<PathNode>();
            var closedSet = new HashSet<int>();
            var cameFrom = new Dictionary<int, int>();

            var startNode = new PathNode
            {
                CellId = fromCellId,
                GCost = 0,
                HCost = GetDistance(fromCellId, toCellId, map)
            };

            openSet.Add(startNode);

            while (openSet.Count > 0)
            {
                var currentNode = openSet.OrderBy(n => n.FCost).First();
                openSet.Remove(currentNode);
                closedSet.Add(currentNode.CellId);

                if (currentNode.CellId == toCellId)
                {
                    // Reconstruct path
                    var path = new List<int>();
                    var current = toCellId;
                    while (cameFrom.ContainsKey(current))
                    {
                        path.Add(current);
                        current = cameFrom[current];
                    }
                    path.Add(fromCellId);
                    path.Reverse();
                    return path;
                }

                var neighbors = GetNeighbors(currentNode.CellId, map);
                foreach (var neighbor in neighbors)
                {
                    if (closedSet.Contains(neighbor))
                        continue;

                    if (!IsCellWalkable(neighbor, map))
                        continue;

                    var tentativeGCost = currentNode.GCost + 1;
                    var neighborNode = openSet.FirstOrDefault(n => n.CellId == neighbor);

                    if (neighborNode == null)
                    {
                        neighborNode = new PathNode
                        {
                            CellId = neighbor,
                            GCost = tentativeGCost,
                            HCost = GetDistance(neighbor, toCellId, map)
                        };
                        openSet.Add(neighborNode);
                    }
                    else if (tentativeGCost < neighborNode.GCost)
                    {
                        neighborNode.GCost = tentativeGCost;
                    }

                    cameFrom[neighbor] = currentNode.CellId;
                }
            }

            return null; // No path found
        }

        /// <summary>
        /// Check if a cell is walkable.
        /// </summary>
        private bool IsCellWalkable(int cellId, MapData map)
        {
            if (map.WalkableCells.TryGetValue(cellId, out var walkable))
            {
                return walkable;
            }

            // Default check - cell must be within map bounds
            return cellId >= 0 && cellId < map.Width * map.Height;
        }

        /// <summary>
        /// Get distance between two cells (heuristic for A*).
        /// </summary>
        private int GetDistance(int cellId1, int cellId2, MapData map)
        {
            var (x1, y1) = CellIdToCoordinates(cellId1, map.Width);
            var (x2, y2) = CellIdToCoordinates(cellId2, map.Width);
            return Math.Abs(x1 - x2) + Math.Abs(y1 - y2);
        }

        /// <summary>
        /// Get neighboring cells.
        /// </summary>
        private List<int> GetNeighbors(int cellId, MapData map)
        {
            var (x, y) = CellIdToCoordinates(cellId, map.Width);
            var neighbors = new List<int>();

            // Check four directions (up, down, left, right)
            var directions = new[] { (-1, 0), (1, 0), (0, -1), (0, 1) };
            foreach (var (dx, dy) in directions)
            {
                var newX = x + dx;
                var newY = y + dy;
                if (newX >= 0 && newX < map.Width && newY >= 0 && newY < map.Height)
                {
                    var newCellId = CoordinatesToCellId(newX, newY, map.Width);
                    neighbors.Add(newCellId);
                }
            }

            return neighbors;
        }

        /// <summary>
        /// Convert cell ID to coordinates.
        /// </summary>
        private (int x, int y) CellIdToCoordinates(int cellId, int width)
        {
            return (cellId % width, cellId / width);
        }

        /// <summary>
        /// Convert coordinates to cell ID.
        /// </summary>
        private int CoordinatesToCellId(int x, int y, int width)
        {
            return y * width + x;
        }

        private class PathNode
        {
            public int CellId { get; set; }
            public int GCost { get; set; }
            public int HCost { get; set; }
            public int FCost => GCost + HCost;
        }
    }
}

