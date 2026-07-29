import math
from typing import Dict, List, Any

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, 
    QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsPathItem,
    QCheckBox, QFrame
)
from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QLinearGradient
)

class GraphNode(QGraphicsItem):
    """Base class for a node in the graph (Gesture or Action)."""
    
    TYPE_GESTURE = 1
    TYPE_CHAIN_START = 2
    TYPE_ACTION_STATIC = 3
    TYPE_ACTION_CHAIN = 4

    def __init__(self, node_id: str, label: str, node_type: int):
        super().__init__()
        self.node_id = node_id
        self.label = label
        self.node_type = node_type
        
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        # Avoid ItemIsMovable to keep layout controlled by algorithm
        
        # Base dimensions
        self.width = 120
        self.height = 40
        if self.node_type in (self.TYPE_GESTURE, self.TYPE_CHAIN_START):
            self.width = 80
            self.height = 80
            
        self.pulse_phase = 0.0

    def boundingRect(self) -> QRectF:
        # Add padding for glow
        padding = 20
        return QRectF(-self.width/2 - padding, -self.height/2 - padding, 
                      self.width + padding*2, self.height + padding*2)

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        
        rect = QRectF(-self.width/2, -self.height/2, self.width, self.height)
        
        if self.node_type in (self.TYPE_GESTURE, self.TYPE_CHAIN_START):
            # Diamond shape for Gestures
            path = QPainterPath()
            path.moveTo(0, -self.height/2)
            path.lineTo(self.width/2, 0)
            path.lineTo(0, self.height/2)
            path.lineTo(-self.width/2, 0)
            path.closeSubpath()
            
            # Glow setup
            glow_color = QColor(27, 198, 212, 100) # Neon green/cyan base
            core_color = QColor(11, 156, 168)
            border_color = QColor(40, 224, 238)
            
            if self.node_type == self.TYPE_CHAIN_START:
                glow_color = QColor(245, 158, 11, 100) # Yellow/orange
                core_color = QColor(217, 119, 6)
                border_color = QColor(251, 191, 36)
                
            # Pulsing effect (simulated via static phase updated by timer)
            pulse_alpha = int(100 + math.sin(self.pulse_phase) * 50)
            glow_color.setAlpha(pulse_alpha)
            
            # Draw glow
            painter.setPen(Qt.NoPen)
            painter.setBrush(glow_color)
            painter.translate(0, 2)
            painter.drawPath(path)
            painter.translate(0, -2)
            
            # Draw core
            painter.setBrush(core_color)
            painter.setPen(QPen(border_color, 2))
            painter.drawPath(path)
            
            # Draw text
            painter.setPen(Qt.white)
            font = QFont("Inter", 10, QFont.Bold)
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignCenter | Qt.TextWordWrap, self.label)
            
            if self.node_type == self.TYPE_CHAIN_START:
                painter.setPen(QColor(255, 255, 255, 150))
                font.setPointSize(7)
                painter.setFont(font)
                painter.drawText(QRectF(-self.width/2, self.height/2, self.width, 20), Qt.AlignCenter, "Chain Start")
                
        else:
            # Rounded Rectangle for Actions
            glow_color = QColor(59, 130, 246, 100) # Blue for static
            core_color = QColor(30, 58, 138)
            border_color = QColor(96, 165, 250)
            
            if self.node_type == self.TYPE_ACTION_CHAIN:
                glow_color = QColor(239, 68, 68, 100) # Red for chain
                core_color = QColor(153, 27, 27)
                border_color = QColor(248, 113, 113)
                
            # Draw glow
            painter.setPen(Qt.NoPen)
            painter.setBrush(glow_color)
            painter.drawRoundedRect(rect.adjusted(-2, -2, 2, 6), 12, 12)
            
            # Draw core
            painter.setBrush(core_color)
            painter.setPen(QPen(border_color, 2))
            painter.drawRoundedRect(rect, 10, 10)
            
            # Draw text
            painter.setPen(Qt.white)
            font = QFont("Inter", 10, QFont.Bold)
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignCenter | Qt.TextWordWrap, self.label)

    def advance_pulse(self):
        self.pulse_phase += 0.1
        if self.pulse_phase > math.pi * 2:
            self.pulse_phase = 0.0
        self.update()


class GraphEdge(QGraphicsPathItem):
    """An edge connecting a gesture to an action, labeled with the context."""
    
    TYPE_STATIC = 1
    TYPE_CHAIN = 2
    
    def __init__(self, source: GraphNode, dest: GraphNode, context_label: str, edge_type: int):
        super().__init__()
        self.source = source
        self.dest = dest
        self.context_label = context_label
        self.edge_type = edge_type
        self.setZValue(-1) # Behind nodes
        self.update_path()
        
    def update_path(self):
        path = QPainterPath()
        p1 = self.source.pos()
        p2 = self.dest.pos()
        
        # Determine anchor points
        p1 = QPointF(p1.x() + self.source.width/2, p1.y())
        p2 = QPointF(p2.x() - self.dest.width/2, p2.y())
        
        path.moveTo(p1)
        
        # Smooth cubic bezier curve
        dx = p2.x() - p1.x()
        ctrl1 = QPointF(p1.x() + dx/2, p1.y())
        ctrl2 = QPointF(p1.x() + dx/2, p2.y())
        
        path.cubicTo(ctrl1, ctrl2, p2)
        self.setPath(path)
        
    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        
        path = self.path()
        
        # Styling based on type
        if self.edge_type == self.TYPE_STATIC:
            color = QColor(45, 212, 191) # Cyan
            thickness = 2
        else:
            color = QColor(249, 115, 22) # Orange/Red
            thickness = 3
            
        # Draw outer subtle glow
        glow_pen = QPen(QColor(color.red(), color.green(), color.blue(), 50), thickness + 4)
        painter.setPen(glow_pen)
        painter.drawPath(path)
        
        # Draw main line
        main_pen = QPen(color, thickness)
        painter.setPen(main_pen)
        painter.drawPath(path)
        
        # Draw context label midway
        p1 = self.source.pos()
        p2 = self.dest.pos()
        mid_x = (p1.x() + self.source.width/2 + p2.x() - self.dest.width/2) / 2
        mid_y = (p1.y() + p2.y()) / 2
        
        # Adjust label position slightly based on curve
        label_rect = QRectF(mid_x - 50, mid_y - 12 - 10, 100, 24)
        
        # Label background
        painter.setBrush(QColor(30, 33, 40, 200)) # Dark transparent bg
        painter.setPen(QPen(QColor(255, 255, 255, 50), 1))
        painter.drawRoundedRect(label_rect, 4, 4)
        
        # Label text
        painter.setPen(QColor(220, 220, 220))
        font = QFont("Inter", 8, QFont.Medium)
        painter.setFont(font)
        painter.drawText(label_rect, Qt.AlignCenter, self.context_label)


class GraphView(QGraphicsView):
    """Interactive canvas for the graph UI."""
    def __init__(self, scene: QGraphicsScene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.Antialiasing)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        
        # Neon dark theme grid background
        self.setBackgroundBrush(QColor(15, 16, 21))
        
        self.zoom_factor = 1.0

    def drawBackground(self, painter: QPainter, rect: QRectF):
        super().drawBackground(painter, rect)
        
        # Subtle grid
        grid_size = 50
        left = int(rect.left()) - (int(rect.left()) % grid_size)
        top = int(rect.top()) - (int(rect.top()) % grid_size)
        
        painter.setPen(QPen(QColor(255, 255, 255, 10), 1))
        
        x = left
        while x < rect.right():
            painter.drawLine(x, rect.top(), x, rect.bottom())
            x += grid_size
            
        y = top
        while y < rect.bottom():
            painter.drawLine(rect.left(), y, rect.right(), y)
            y += grid_size

    def wheelEvent(self, event):
        # Smooth zoom
        zoom_in_factor = 1.15
        zoom_out_factor = 1.0 / zoom_in_factor
        
        if event.angleDelta().y() > 0:
            zoom_factor = zoom_in_factor
        else:
            zoom_factor = zoom_out_factor
            
        self.scale(zoom_factor, zoom_factor)
        self.zoom_factor *= zoom_factor


class GraphViewPage(QWidget):
    """
    Graph View UI tab. True Mathematical Vertex-Edge Graph.
    Pure read-only visual layer over ActionRegistry mappings.
    Zero core logic impact.
    """
    def __init__(self, action_registry, parent=None):
        super().__init__(parent)
        self.action_registry = action_registry
        self.auto_update = True
        
        # Timers
        self.pulse_timer = QTimer(self)
        self.pulse_timer.timeout.connect(self._pulse_nodes)
        self.pulse_timer.start(50) # 20fps pulse animation
        
        self.setup_ui()
        
        # Subscribe to registry changes natively
        self.action_registry.config_changed.connect(self._on_registry_changed)
        
        # Initial render deferred slightly to let UI settle
        QTimer.singleShot(100, self.refresh_graph)

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(10)
        
        # Top Control Bar
        control_bar = QWidget()
        control_bar.setFixedHeight(50)
        control_bar.setStyleSheet("""
            QWidget {
                background: #1E2128;
                border-bottom: 1px solid rgba(255,255,255,0.05);
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
            }
            QPushButton {
                background: #252833;
                color: #C8C8D8;
                border: 1px solid rgba(255,255,255,0.1);
                border-radius: 8px;
                padding: 6px 16px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #2D3040;
                color: #FFF;
                border-color: rgba(27,198,212,0.4);
            }
            QCheckBox {
                color: #AAA;
                font-size: 12px;
                font-weight: 500;
            }
        """)
        
        cb_layout = QHBoxLayout(control_bar)
        cb_layout.setContentsMargins(16, 0, 16, 0)
        
        title_lbl = QLabel("Mapping Topology")
        title_lbl.setStyleSheet("color: #1BC6D4; font-size: 14px; font-weight: bold; background: transparent; border: none;")
        cb_layout.addWidget(title_lbl)
        
        cb_layout.addStretch()
        
        self.auto_update_chk = QCheckBox("Auto Update Graph")
        self.auto_update_chk.setChecked(True)
        self.auto_update_chk.toggled.connect(self._on_auto_update_toggled)
        cb_layout.addWidget(self.auto_update_chk)
        
        refresh_btn = QPushButton("Refresh Graph / Memory Dump")
        refresh_btn.clicked.connect(self.refresh_graph)
        cb_layout.addWidget(refresh_btn)
        
        main_layout.addWidget(control_bar)
        
        # Graph Scene & View
        self.scene = QGraphicsScene()
        self.view = GraphView(self.scene)
        self.view.setStyleSheet("""
            QGraphicsView {
                border: none;
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
            }
        """)
        
        # Setup container for view and floating legend
        view_container = QWidget()
        view_layout = QVBoxLayout(view_container)
        view_layout.setContentsMargins(0,0,0,0)
        view_layout.addWidget(self.view)
        
        main_layout.addWidget(view_container, stretch=1)
        
        # Floating Legend
        self.setup_legend(view_container)

    def setup_legend(self, parent_widget):
        self.legend = QFrame(parent_widget)
        self.legend.setStyleSheet("""
            QFrame {
                background: rgba(20, 22, 28, 0.85);
                border: 1px solid rgba(255,255,255,0.1);
                border-radius: 8px;
            }
            QLabel {
                background: transparent;
                border: none;
                color: #CCC;
                font-size: 11px;
            }
        """)
        
        leg_layout = QVBoxLayout(self.legend)
        leg_layout.setContentsMargins(10, 8, 10, 8)
        leg_layout.setSpacing(6)
        
        title = QLabel("Legend")
        title.setStyleSheet("color: #FFF; font-weight: bold; font-size: 12px;")
        leg_layout.addWidget(title)
        
        def add_item(text, color, shape="circle"):
            row = QHBoxLayout()
            row.setContentsMargins(0,0,0,0)
            icon = QLabel()
            icon.setFixedSize(12, 12)
            if shape == "diamond":
                # Simulated with rotated box in CSS for simplicity here, or just colored box
                icon.setStyleSheet(f"background: {color}; border-radius: 2px;") 
            elif shape == "rect":
                icon.setStyleSheet(f"background: {color}; border-radius: 3px;")
            elif shape == "line":
                icon.setFixedSize(20, 2)
                icon.setStyleSheet(f"background: {color};")
            else:
                icon.setStyleSheet(f"background: {color}; border-radius: 6px;")
            
            lbl = QLabel(text)
            row.addWidget(icon)
            row.addWidget(lbl)
            row.addStretch()
            leg_layout.addLayout(row)
            
        add_item("Gesture Node", "#1BC6D4", "diamond")
        add_item("Chain Start Node", "#F59E0B", "diamond")
        add_item("Static Action", "#3B82F6", "rect")
        add_item("Chain Action", "#EF4444", "rect")
        add_item("Static Mapping", "#2DD4BF", "line")
        add_item("Chain Mapping", "#F97316", "line")
        
        # Position at bottom right (will need manual update on resize if relying on absolute pos,
        # but for simplicity we rely on layout or let it float)
        # We'll just position it via absolute coords relative to the view container
        self.legend.move(20, 20)
        self.legend.resize(160, 160)
        self.legend.raise_()

    def _on_auto_update_toggled(self, checked):
        self.auto_update = checked

    def _on_registry_changed(self, meta: dict):
        if self.auto_update:
            # Rebuild graph if auto-update is ON
            self.refresh_graph()

    def _pulse_nodes(self):
        for item in self.scene.items():
            if isinstance(item, GraphNode):
                item.advance_pulse()

    def refresh_graph(self):
        """Reads registry and rebuilds the visual structured graph model."""
        self.scene.clear()
        
        static_maps = self.action_registry.get_static_mappings()
        chain_maps = self.action_registry.get_all_chain_mappings()
        
        # Node tracking for True Deduplication
        # Key: "gesture:{name}", "action:{id}"
        nodes_dict: Dict[str, GraphNode] = {}
        edges_list: List[GraphEdge] = []
        
        # Helper to get or create Gesture node
        def get_gesture_node(gest_name: str, is_chain_start: bool) -> GraphNode:
            key = f"gesture:{gest_name}"
            if key not in nodes_dict:
                ntype = GraphNode.TYPE_CHAIN_START if is_chain_start else GraphNode.TYPE_GESTURE
                node = GraphNode(key, gest_name, ntype)
                nodes_dict[key] = node
                self.scene.addItem(node)
            else:
                # If a node already exists but we now know it's a chain start, upgrade it visually
                if is_chain_start and nodes_dict[key].node_type == GraphNode.TYPE_GESTURE:
                    nodes_dict[key].node_type = GraphNode.TYPE_CHAIN_START
                    nodes_dict[key].update()
            return nodes_dict[key]
            
        def get_action_node(action_id: str, action_name: str, is_chain: bool) -> GraphNode:
            # We create unique action nodes per branch to keep tree layout clean from right-side tangles,
            # but we deduplicate left-side gesture nodes.
            ntype = GraphNode.TYPE_ACTION_CHAIN if is_chain else GraphNode.TYPE_ACTION_STATIC
            uid = f"action_{len(nodes_dict)}_{action_id}"
            node = GraphNode(uid, action_name, ntype)
            nodes_dict[uid] = node
            self.scene.addItem(node)
            return node

        # Process Static
        # static_maps structure: dict mapping (gesture_id, context) -> action_id
        for (g_name, ctx), a_id in static_maps.items():
            a_name = self.action_registry.get_action_name(a_id)
            
            if not g_name or not a_id: continue
            
            g_node = get_gesture_node(g_name, False)
            a_node = get_action_node(a_id, a_name, False)
            
            edge = GraphEdge(g_node, a_node, ctx, GraphEdge.TYPE_STATIC)
            edges_list.append(edge)
            self.scene.addItem(edge)
            
        # Process Chains (Step-by-step expansion)
        for item in chain_maps:
            if isinstance(item, dict):
                seq = item.get("sequence", [])
                ctx = item.get("context", "GLOBAL")
                a_id = item.get("action_id", "")
            else:
                seq = getattr(item, "sequence", [])
                ctx = getattr(item, "context", "GLOBAL")
                a_id = getattr(item, "action_id", "")
                
            a_name = self.action_registry.get_action_name(a_id)
            
            if not seq or not a_id: continue
            
            # Expand the chain sequence
            # First gesture is the root Chain Start
            prev_node = get_gesture_node(seq[0], True)
            
            # Link subsequent gestures in the chain
            for i in range(1, len(seq)):
                # We append a depth marker to intermediate chain nodes to keep them distinct 
                # from the main root gesture nodes, preventing circular/backward graphs.
                intermediate_key = f"{seq[i]}_step{i}_{ctx}"
                
                # Check if this exact step node exists, else create it
                step_node_id = f"gesture:{intermediate_key}"
                if step_node_id not in nodes_dict:
                    step_node = GraphNode(step_node_id, seq[i], GraphNode.TYPE_GESTURE)
                    nodes_dict[step_node_id] = step_node
                    self.scene.addItem(step_node)
                else:
                    step_node = nodes_dict[step_node_id]
                    
                # Edge between sequence steps
                edge = GraphEdge(prev_node, step_node, "next", GraphEdge.TYPE_CHAIN)
                edges_list.append(edge)
                self.scene.addItem(edge)
                
                prev_node = step_node
                
            # Final link to Action
            a_node = get_action_node(a_id, a_name, True)
            edge = GraphEdge(prev_node, a_node, ctx, GraphEdge.TYPE_CHAIN)
            edges_list.append(edge)
            self.scene.addItem(edge)
            
        # --- Layout Engine (Hierarchical Left-to-Right DAG) ---
        
        # 1. Find absolute root nodes (Gestures that have NO incoming edges)
        incoming_counts = {node: 0 for node in nodes_dict.values()}
        for edge in edges_list:
            incoming_counts[edge.dest] += 1
            
        roots = [node for node, count in incoming_counts.items() if count == 0]
        roots.sort(key=lambda n: n.label)
        
        # Positioning parameters
        start_x = -500
        start_y = -300
        v_spacing = 120
        h_spacing = 280
        
        # Recursive function to layout a node and its descendants
        # Returns the total bounding height used by this subtree to push the next root down
        def layout_node_tree(node: GraphNode, depth: int, current_y: float) -> float:
            # Find all outgoing children
            children = [edge.dest for edge in edges_list if edge.source == node]
            
            # Base case: Leaf node (Action)
            if not children:
                node.setPos(start_x + (depth * h_spacing), current_y)
                return current_y + float(v_spacing)
                
            # Recursive case: Layout all children and center this node vertically relative to them
            child_y = current_y
            for child in children:
                # Layout branch
                next_y = layout_node_tree(child, depth + 1, child_y)
                child_y = next_y
                
            # Center this node vertically among its immediate children
            min_child_y = children[0].y()
            max_child_y = children[-1].y()
            center_y = (min_child_y + max_child_y) / 2.0
            
            node.setPos(start_x + (depth * h_spacing), center_y)
            
            # Return the maximum Y consumed by to ensure the next root doesn't overlap
            return float(child_y)
            
        # Execute layout
        current_y_track = float(start_y)
        for root in roots:
            current_y_track = layout_node_tree(root, 0, current_y_track) + float(v_spacing / 2.0)
            
        # Update all edge paths after all nodes have been positioned
        for edge in edges_list:
            edge.update_path()
            
        # Fit view
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-100, -100, 100, 100))
        # Optional: Auto-frame scale - avoiding doing this constantly to preserve user zoom
        # self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Keep legend top-left but slightly inset
        # self.legend.move(20, 20) 
