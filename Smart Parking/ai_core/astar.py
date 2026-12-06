
import heapq

class AStarPathfinder:
    def __init__(self, cols=5, rows=4):
        self.cols = cols
        self.rows = rows
        # Giả định Cổng ra (Exit) nằm ở góc dưới cùng bên phải (Hàng 3, Cột 4)
        self.exit_node = (3, 4) 

    def heuristic(self, a, b):
        """Sử dụng khoảng cách Manhattan để tính trọng số dự đoán"""
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def get_neighbors(self, node):
        """Lấy các ô kề cạnh (Trên, Dưới, Trái, Phải)"""
        neighbors = []
        r, c = node
        if r > 0: neighbors.append((r - 1, c))
        if r < self.rows - 1: neighbors.append((r + 1, c))
        if c > 0: neighbors.append((r, c - 1))
        if c < self.cols - 1: neighbors.append((r, c + 1))
        return neighbors

    def find_path(self, start_slot_id):
        """Tìm đường từ ô đỗ (VD: 'A01') đến Cổng ra"""
        # Chuyển đổi mã ô thành tọa độ Grid (A01 -> Hàng 0, Cột 0)
        idx = int(start_slot_id[1:]) - 1
        start_node = (idx // self.cols, idx % self.cols)
        
        frontier = []
        heapq.heappush(frontier, (0, start_node))
        came_from = {start_node: None}
        cost_so_far = {start_node: 0}
        
        while frontier:
            current = heapq.heappop(frontier)[1]
            
            if current == self.exit_node:
                break
                
            for next_node in self.get_neighbors(current):
                new_cost = cost_so_far[current] + 1
                if next_node not in cost_so_far or new_cost < cost_so_far[next_node]:
                    cost_so_far[next_node] = new_cost
                    priority = new_cost + self.heuristic(self.exit_node, next_node)
                    heapq.heappush(frontier, (priority, next_node))
                    came_from[next_node] = current
                    
        # Truy vết lại đường đi
        current = self.exit_node
        path = []
        while current != start_node:
            path.append(current)
            current = came_from[current]
        path.append(start_node)
        path.reverse()
        return path